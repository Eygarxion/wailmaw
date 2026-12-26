package com.wailmaw.client.rig;

import org.joml.Matrix4f;
import org.joml.Quaternionf;
import org.joml.Vector3f;

public final class RigPose {

    public final RigModel model;
    public final Quaternionf[] rot;
    public final Vector3f[] pos;
    public final Vector3f[] scale;

    public RigPose(RigModel model) {
        this.model = model;
        int n = model.size();
        rot = new Quaternionf[n];
        pos = new Vector3f[n];
        scale = new Vector3f[n];
        for (int i = 0; i < n; i++) {
            rot[i] = new Quaternionf(model.rest[i]);
            pos[i] = new Vector3f();
            scale[i] = new Vector3f(1);
        }
    }

    public void blend(RigPose o, float w, boolean[] mask) {
        if (w <= 0.0005F) {
            return;
        }
        for (int i = 0; i < rot.length; i++) {
            if (mask != null && !mask[i]) {
                continue;
            }
            if (w >= 0.9995F) {
                rot[i].set(o.rot[i]);
                pos[i].set(o.pos[i]);
                scale[i].set(o.scale[i]);
            } else {
                rot[i].slerp(o.rot[i], w);
                pos[i].lerp(o.pos[i], w);
                scale[i].lerp(o.scale[i], w);
            }
        }
    }

    public void add(RigPose o, RigClip clip, float w) {
        Quaternionf d = new Quaternionf(),
            id = new Quaternionf();
        for (int i = 0; i < rot.length; i++) {
            if (clip.moves(i)) {
                model.rest[i].conjugate(d).mul(o.rot[i]);
                rot[i].mul(id.identity().slerp(d, w));
                pos[i].fma(w, o.pos[i]);
            }
        }
    }

    public void mirror(RigPose dest) {
        for (int i = 0; i < rot.length; i++) {
            int o = model.mirror[i];
            Quaternionf q = rot[o];
            dest.rot[i].set(q.x, -q.y, -q.z, q.w);
            dest.pos[i].set(-pos[o].x, pos[o].y, pos[o].z);
            dest.scale[i].set(scale[o]);
        }
    }

    public void set(RigPose o) {
        for (int i = 0; i < rot.length; i++) {
            rot[i].set(o.rot[i]);
            pos[i].set(o.pos[i]);
            scale[i].set(o.scale[i]);
        }
    }

    public void bone(int i, Matrix4f parent, Matrix4f out) {
        float x = model.pivot[i * 3];
        float y = model.pivot[i * 3 + 1];
        float z = model.pivot[i * 3 + 2];
        if (parent == null) {
            out.identity();
        } else {
            out.set(parent);
        }
        out.translate(x + pos[i].x, y + pos[i].y, z + pos[i].z).rotate(rot[i]);
        Vector3f s = scale[i];
        if (s.x != 1 || s.y != 1 || s.z != 1) {
            out.scale(s.x, s.y, s.z);
        }
        out.translate(-x, -y, -z);
    }
}
