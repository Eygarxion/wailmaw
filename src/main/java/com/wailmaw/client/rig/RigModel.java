package com.wailmaw.client.rig;

import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.blaze3d.vertex.VertexConsumer;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import org.joml.Matrix3f;
import org.joml.Matrix4f;
import org.joml.Quaternionf;
import org.joml.Vector3f;

// reads the geo.json Blockbench exports. Y up, facing -Z, 1 unit = 1 block
public final class RigModel {

    private static final float PX = 1.0F / 16.0F;
    public final String[] names;
    public final int[] parent;
    public final float[] pivot;
    // degrees, X applied first
    public final float[] restEuler;
    public final Quaternionf[] rest;
    public final int[] mirror;
    private final Quad[][] quads;
    private final Map<String, Integer> index = new HashMap<>();
    public final int quadCount;

    private record Quad(float[] xyz, float[] uv, float nx, float ny, float nz) {}

    private RigModel(List<JsonObject> bones, float texW, float texH) {
        int n = bones.size();
        names = new String[n];
        parent = new int[n];
        pivot = new float[n * 3];
        restEuler = new float[n * 3];
        rest = new Quaternionf[n];
        mirror = new int[n];
        quads = new Quad[n][];
        int total = 0;
        for (int i = 0; i < n; i++) {
            JsonObject b = bones.get(i);
            names[i] = b.get("name").getAsString();
            index.put(names[i], i);
            parent[i] = b.has("parent") ? index.get(b.get("parent").getAsString()) : -1;
            float[] p = vec(b, "pivot");
            float[] r = vec(b, "rotation");
            pivot[i * 3] = -p[0] * PX;
            pivot[i * 3 + 1] = p[1] * PX;
            pivot[i * 3 + 2] = p[2] * PX;
            restEuler[i * 3] = -r[0];
            restEuler[i * 3 + 1] = -r[1];
            restEuler[i * 3 + 2] = r[2];
            rest[i] = euler(-r[0], -r[1], r[2], new Quaternionf());
            List<Quad> out = new ArrayList<>();
            if (b.has("cubes")) {
                for (JsonElement c : b.getAsJsonArray("cubes")) {
                    bakeCube(c.getAsJsonObject(), texW, texH, out);
                }
            }
            quads[i] = out.toArray(Quad[]::new);
            total += out.size();
        }
        quadCount = total;
        for (int i = 0; i < n; i++) {
            String s = names[i];
            String o = s.contains("_L") ? s.replace("_L", "_R") : s.contains("_R") ? s.replace("_R", "_L") : s;
            mirror[i] = index.getOrDefault(o, i);
        }
    }

    public static RigModel parse(JsonObject root) {
        JsonObject geo = root.getAsJsonArray("minecraft:geometry").get(0).getAsJsonObject();
        JsonObject d = geo.getAsJsonObject("description");
        List<JsonObject> in = new ArrayList<>();
        geo.getAsJsonArray("bones").forEach(e -> in.add(e.getAsJsonObject()));
        // parents have to come before their children
        List<JsonObject> sorted = new ArrayList<>();
        List<String> done = new ArrayList<>();
        while (sorted.size() < in.size()) {
            int before = sorted.size();
            for (JsonObject b : in) {
                String name = b.get("name").getAsString();
                if (!done.contains(name) && (!b.has("parent") || done.contains(b.get("parent").getAsString()))) {
                    sorted.add(b);
                    done.add(name);
                }
            }
            if (sorted.size() == before) {
                throw new IllegalArgumentException("Bone with an unknown parent in " + d.get("identifier"));
            }
        }
        return new RigModel(sorted, d.get("texture_width").getAsFloat(), d.get("texture_height").getAsFloat());
    }

    private static float[] vec(JsonObject o, String key) {
        if (!o.has(key)) {
            return new float[3];
        }
        JsonArray a = o.getAsJsonArray(key);
        return new float[] { a.get(0).getAsFloat(), a.get(1).getAsFloat(), a.get(2).getAsFloat() };
    }

    private static void bakeCube(JsonObject c, float tw, float th, List<Quad> out) {
        float[] o = vec(c, "origin");
        float[] s = vec(c, "size");
        float[] r = vec(c, "rotation");
        float[] p = vec(c, "pivot");
        float g = c.has("inflate") ? c.get("inflate").getAsFloat() : 0.0F;
        float x0 = -(o[0] + s[0]) - g;
        float x1 = -o[0] + g;
        float y0 = o[1] - g;
        float y1 = o[1] + s[1] + g;
        float z0 = o[2] - g;
        float z1 = o[2] + s[2] + g;
        Quaternionf q = euler(-r[0], -r[1], r[2], new Quaternionf());
        Vector3f piv = new Vector3f(-p[0], p[1], p[2]);
        if (!c.has("uv") || !c.get("uv").isJsonObject()) {
            return;
        }
        for (Map.Entry<String, JsonElement> e : c.getAsJsonObject("uv").entrySet()) {
            JsonObject f = e.getValue().getAsJsonObject();
            JsonArray uv = f.getAsJsonArray("uv"),
                sz = f.getAsJsonArray("uv_size");
            float u0 = uv.get(0).getAsFloat();
            float v0 = uv.get(1).getAsFloat();
            float u1 = u0 + sz.get(0).getAsFloat();
            float v1 = v0 + sz.get(1).getAsFloat();
            if (u0 == u1 || v0 == v1) {
                continue;
            }
            // top-left, top-right, bottom-right, bottom-left seen from outside
            float[] k;
            Vector3f nrm;
            switch (e.getKey()) {
                case "north" -> {
                    k = new float[] { x1, y1, z0, x0, y1, z0, x0, y0, z0, x1, y0, z0 };
                    nrm = new Vector3f(0, 0, -1);
                }
                case "south" -> {
                    k = new float[] { x0, y1, z1, x1, y1, z1, x1, y0, z1, x0, y0, z1 };
                    nrm = new Vector3f(0, 0, 1);
                }
                case "east" -> {
                    k = new float[] { x1, y1, z1, x1, y1, z0, x1, y0, z0, x1, y0, z1 };
                    nrm = new Vector3f(1, 0, 0);
                }
                case "west" -> {
                    k = new float[] { x0, y1, z0, x0, y1, z1, x0, y0, z1, x0, y0, z0 };
                    nrm = new Vector3f(-1, 0, 0);
                }
                case "up" -> {
                    k = new float[] { x0, y1, z0, x1, y1, z0, x1, y1, z1, x0, y1, z1 };
                    nrm = new Vector3f(0, 1, 0);
                    float a = u0;
                    float b = v0;
                    u0 = u1;
                    v0 = v1;
                    u1 = a;
                    v1 = b;
                }
                case "down" -> {
                    k = new float[] { x0, y0, z1, x1, y0, z1, x1, y0, z0, x0, y0, z0 };
                    nrm = new Vector3f(0, -1, 0);
                    float a = u0;
                    float b = v0;
                    u0 = u1;
                    v0 = v1;
                    u1 = a;
                    v1 = b;
                }
                default -> {
                    continue;
                }
            }
            float[] xyz = new float[12];
            Vector3f v = new Vector3f();
            for (int i = 0; i < 4; i++) {
                v.set(k[i * 3], k[i * 3 + 1], k[i * 3 + 2]).sub(piv);
                q.transform(v).add(piv).mul(PX);
                xyz[i * 3] = v.x;
                xyz[i * 3 + 1] = v.y;
                xyz[i * 3 + 2] = v.z;
            }
            q.transform(nrm);
            float eu = 0.004F * Math.signum(u1 - u0);
            float ev = 0.004F * Math.signum(v1 - v0);
            float a = (u0 + eu) / tw;
            float b = (v0 + ev) / th;
            float cc = (u1 - eu) / tw;
            float dd = (v1 - ev) / th;
            out.add(new Quad(xyz, new float[] { a, b, cc, b, cc, dd, a, dd }, nrm.x, nrm.y, nrm.z));
        }
    }

    public int bone(String name) {
        return index.getOrDefault(name, -1);
    }

    public int size() {
        return names.length;
    }

    public boolean[] subtree(String... roots) {
        boolean[] m = new boolean[size()];
        for (int i = 0; i < m.length; i++) {
            m[i] = parent[i] >= 0 && m[parent[i]];
            for (String r : roots) {
                m[i] |= names[i].equals(r);
            }
        }
        return m;
    }

    public static Quaternionf euler(float x, float y, float z, Quaternionf dest) {
        return dest.rotationZYX(z * ((float) Math.PI / 180), y * ((float) Math.PI / 180), x * ((float) Math.PI / 180));
    }

    public void render(
        PoseStack.Pose pose,
        VertexConsumer buf,
        Matrix4f[] bones,
        boolean[] mask,
        int light,
        int overlay,
        int color
    ) {
        Matrix4f m = new Matrix4f();
        Matrix3f nm = new Matrix3f();
        Vector3f v = new Vector3f();
        for (int b = 0; b < quads.length; b++) {
            Quad[] qs = quads[b];
            if (qs.length == 0 || (mask != null && !mask[b])) {
                continue;
            }
            pose.pose().mul(bones[b], m);
            bones[b].get3x3(nm);
            pose.normal().mul(nm, nm);
            for (Quad q : qs) {
                nm.transform(q.nx, q.ny, q.nz, v).normalize();
                float nx = v.x;
                float ny = v.y;
                float nz = v.z;
                for (int i = 0; i < 4; i++) {
                    m.transformPosition(q.xyz[i * 3], q.xyz[i * 3 + 1], q.xyz[i * 3 + 2], v);
                    buf.addVertex(v.x, v.y, v.z, color, q.uv[i * 2], q.uv[i * 2 + 1], overlay, light, nx, ny, nz);
                }
            }
        }
    }
}
