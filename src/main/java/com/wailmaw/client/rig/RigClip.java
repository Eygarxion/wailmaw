package com.wailmaw.client.rig;

import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import org.joml.Quaternionf;

public final class RigClip {

    public final String name;
    public final float length;
    public final boolean loop;
    // seconds -> event name
    public final List<Marker> markers;
    private final Track[] rot;
    private final Track[] pos;
    private final Track[] scl;
    private final RigModel model;

    public record Marker(float time, String name) {}

    private record Track(float[] t, float[] v) {
        void at(float time, float[] out) {
            int n = t.length;
            if (n == 1 || time <= t[0]) {
                out[0] = v[0];
                out[1] = v[1];
                out[2] = v[2];
                return;
            }
            int lo = 0;
            int hi = n - 1;
            if (time >= t[hi]) {
                lo = hi * 3;
                out[0] = v[lo];
                out[1] = v[lo + 1];
                out[2] = v[lo + 2];
                return;
            }
            while (hi - lo > 1) {
                int mid = (lo + hi) >>> 1;
                if (t[mid] <= time) {
                    lo = mid;
                } else {
                    hi = mid;
                }
            }
            float f = (time - t[lo]) / (t[hi] - t[lo]);
            for (int i = 0; i < 3; i++) {
                float a = v[lo * 3 + i];
                out[i] = a + (v[hi * 3 + i] - a) * f;
            }
        }
    }

    RigClip(String name, JsonObject json, RigModel model) {
        this.name = name;
        this.model = model;
        length = json.get("animation_length").getAsFloat();
        loop = json.has("loop") && json.get("loop").getAsString().equals("true");
        int n = model.size();
        rot = new Track[n];
        pos = new Track[n];
        scl = new Track[n];
        if (json.has("bones")) {
            for (Map.Entry<String, JsonElement> e : json.getAsJsonObject("bones").entrySet()) {
                int b = model.bone(e.getKey());
                if (b >= 0) {
                    JsonObject o = e.getValue().getAsJsonObject();
                    rot[b] = track(o.get("rotation"), -1, -1, 1);
                    pos[b] = track(o.get("position"), -1 / 16F, 1 / 16F, 1 / 16F);
                    scl[b] = track(o.get("scale"), 1, 1, 1);
                }
            }
        }
        List<Marker> ms = new ArrayList<>();
        if (json.has("timeline")) {
            for (Map.Entry<String, JsonElement> e : json.getAsJsonObject("timeline").entrySet()) {
                JsonElement v = e.getValue();
                if (v.isJsonArray()) {
                    v.getAsJsonArray().forEach(x -> ms.add(new Marker(Float.parseFloat(e.getKey()), x.getAsString())));
                } else {
                    ms.add(new Marker(Float.parseFloat(e.getKey()), v.getAsString()));
                }
            }
        }
        ms.sort(Comparator.comparingDouble(Marker::time));
        markers = List.copyOf(ms);
    }

    private static Track track(JsonElement e, float sx, float sy, float sz) {
        if (e == null) {
            return null;
        }
        TreeMap<Float, float[]> keys = new TreeMap<>();
        if (e.isJsonObject() && !e.getAsJsonObject().has("post") && !e.getAsJsonObject().has("vector")) {
            for (Map.Entry<String, JsonElement> k : e.getAsJsonObject().entrySet()) {
                keys.put(Float.parseFloat(k.getKey()), value(k.getValue()));
            }
        } else {
            keys.put(0.0F, value(e));
        }
        float[] t = new float[keys.size()];
        float[] v = new float[keys.size() * 3];
        int i = 0;
        for (Map.Entry<Float, float[]> k : keys.entrySet()) {
            t[i] = k.getKey();
            v[i * 3] = k.getValue()[0] * sx;
            v[i * 3 + 1] = k.getValue()[1] * sy;
            v[i * 3 + 2] = k.getValue()[2] * sz;
            i++;
        }
        return t.length == 0 ? null : new Track(t, v);
    }

    private static float[] value(JsonElement e) {
        if (e.isJsonObject()) {
            JsonObject o = e.getAsJsonObject();
            e = o.has("post") ? o.get("post") : o.get("vector");
            if (e.isJsonObject()) {
                e = e.getAsJsonObject().get("vector");
            }
        }
        if (e.isJsonPrimitive()) {
            float f = e.getAsFloat();
            return new float[] { f, f, f };
        }
        JsonArray a = e.getAsJsonArray();
        return new float[] { a.get(0).getAsFloat(), a.get(1).getAsFloat(), a.get(2).getAsFloat() };
    }

    public boolean moves(int bone) {
        return rot[bone] != null || pos[bone] != null || scl[bone] != null;
    }

    public void sample(float time, RigPose out) {
        float t = loop ? ((time % length) + length) % length : Math.max(0, Math.min(time, length));
        float[] v = new float[3];
        RigModel m = model;
        for (int b = 0; b < m.size(); b++) {
            Quaternionf q = out.rot[b];
            if (rot[b] != null) {
                rot[b].at(t, v);
                RigModel.euler(
                    m.restEuler[b * 3] + v[0],
                    m.restEuler[b * 3 + 1] + v[1],
                    m.restEuler[b * 3 + 2] + v[2],
                    q
                );
            } else {
                q.set(m.rest[b]);
            }
            if (pos[b] != null) {
                pos[b].at(t, v);
                out.pos[b].set(v[0], v[1], v[2]);
            } else {
                out.pos[b].zero();
            }
            if (scl[b] != null) {
                scl[b].at(t, v);
                out.scale[b].set(v[0], v[1], v[2]);
            } else {
                out.scale[b].set(1);
            }
        }
    }
}
