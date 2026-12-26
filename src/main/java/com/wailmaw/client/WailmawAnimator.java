package com.wailmaw.client;

import com.wailmaw.client.rig.RigAssets;
import com.wailmaw.client.rig.RigClip;
import com.wailmaw.client.rig.RigModel;
import com.wailmaw.client.rig.RigPose;
import com.wailmaw.entity.WailmawEntity;
import com.wailmaw.entity.WailmawState;
import com.wailmaw.registry.ModContent;
import java.util.ArrayList;
import java.util.List;
import javax.annotation.Nullable;
import net.minecraft.core.BlockPos;
import net.minecraft.core.particles.BlockParticleOption;
import net.minecraft.core.particles.ParticleTypes;
import net.minecraft.sounds.SoundEvent;
import net.minecraft.sounds.SoundSource;
import net.minecraft.util.Mth;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.RenderShape;
import net.minecraft.world.level.block.state.BlockState;
import org.joml.Matrix4f;
import org.joml.Quaternionf;
import org.joml.Vector3f;

// steps are fired from tick(), not from rendering, so you hear them with your back turned too
public final class WailmawAnimator implements WailmawEntity.ClientBrain {

    private static final float DT = 1 / 20F;
    private final WailmawEntity mob;
    private int generation = -1;
    private RigModel model;

    private static final class Layer {

        final WailmawState state;
        final boolean dying;
        final float fade;
        float time;
        float prevTime;
        float weight;
        float prevWeight;

        Layer(WailmawState state, boolean dying, float fade, float weight) {
            this.state = state;
            this.dying = dying;
            this.fade = fade;
            this.weight = prevWeight = weight;
        }
    }

    private static final class Overlay {

        final RigClip clip;
        final boolean additive;
        final boolean[] mask;
        final float in;
        final float out;
        float time;
        float prevTime;

        Overlay(RigClip clip, boolean additive, boolean[] mask, float in, float out) {
            this.clip = clip;
            this.additive = additive;
            this.mask = mask;
            this.in = in;
            this.out = out;
        }

        float weight(float t) {
            return Math.clamp(Math.min(t / in, (clip.length - t) / out), 0, 1);
        }
    }

    private final List<Layer> layers = new ArrayList<>();
    private final List<Overlay> overlays = new ArrayList<>();
    private float speed;
    private float prevSpeed;
    private float walkPhase;
    private float prevWalk;
    private float runPhase;
    private float prevRun;
    private float quadPhase;
    private float prevQuad;
    private float creepPhase;
    private float prevCreep;
    private float clock;
    private float prevClock;
    private float lookYaw;
    private float prevLookYaw;
    private float lookPitch;
    private float prevLookPitch;
    private float stare;
    private float prevStare;
    private int hurtSeen;

    private RigPose pose, a, b;
    private Matrix4f[] world;
    private Quaternionf[] worldRot;
    private boolean[] upper, neck;
    private int neck1;
    private int neck2;
    private int head;
    private Strand[] strands;
    private float lastFrame = -1;

    private static final class Strand {

        final int bone;
        final float length;
        final Vector3f tip = new Vector3f();
        final Vector3f vel = new Vector3f();
        boolean fresh = true;

        Strand(int bone, float length) {
            this.bone = bone;
            this.length = length;
        }
    }

    public WailmawAnimator(WailmawEntity mob) {
        this.mob = mob;
    }

    private boolean ready() {
        RigAssets assets = RigAssets.INSTANCE;
        if (generation != assets.generation) {
            generation = assets.generation;
            model = assets.model("wailmaw");
            layers.clear();
            overlays.clear();
            if (model != null) {
                pose = new RigPose(model);
                a = new RigPose(model);
                b = new RigPose(model);
                int n = model.size();
                world = new Matrix4f[n];
                worldRot = new Quaternionf[n];
                List<Strand> s = new ArrayList<>();
                for (int i = 0; i < n; i++) {
                    world[i] = new Matrix4f();
                    worldRot[i] = new Quaternionf();
                    if (model.names[i].startsWith("moss_")) {
                        s.add(new Strand(i, 0.42F));
                    }
                }
                strands = s.toArray(Strand[]::new);
                upper = model.subtree("spine1");
                neck = model.subtree("neck1");
                neck1 = model.bone("neck1");
                neck2 = model.bone("neck2");
                head = model.bone("head");
            }
        }
        return model != null;
    }

    @Nullable
    private static RigClip clip(String name) {
        return RigAssets.INSTANCE.clip(name);
    }

    private static float fade(WailmawState from, WailmawState to) {
        if (to == WailmawState.STUMBLE || to == WailmawState.POUNCE) {
            return 0.12F;
        }
        if (
            to == WailmawState.SCREAM ||
            from == WailmawState.STUMBLE ||
            from == WailmawState.RISE ||
            from == WailmawState.POUNCE ||
            from == WailmawState.SCREAM
        ) {
            return 0.16F;
        }
        return switch (to) {
            case PEEK -> 0.95F;
            case HIDE -> from == WailmawState.PEEK ? 0.34F : 0.7F;
            case QUAD, CHASE -> 0.25F;
            default -> 0.45F;
        };
    }

    @Override
    public void tick() {
        if (!ready()) {
            return;
        }
        WailmawState state = mob.getState();
        boolean dying = mob.isDeadOrDying();
        Layer top = layers.isEmpty() ? null : layers.getLast();
        if (top == null) {
            layers.add(new Layer(state, dying, 1, 1));
        } else if (top.state != state || top.dying != dying) {
            layers.add(new Layer(state, dying, dying ? 0.2F : fade(top.state, state), 0));
            if (dying) {
                overlays.clear();
            }
        }
        for (Layer l : layers) {
            l.prevTime = l.time;
            l.time += DT;
            l.prevWeight = l.weight;
            l.weight = Math.min(1, l.weight + DT / l.fade);
        }
        for (int i = layers.size() - 1; i > 0; i--) {
            if (layers.get(i).prevWeight >= 1) {
                layers.subList(0, i).clear();
                break;
            }
        }
        prevClock = clock;
        clock += DT;

        // tied to the real speed, otherwise the feet slide
        double dx = mob.getX() - mob.xo;
        double dz = mob.getZ() - mob.zo;
        float v = (float) Math.min(1.2, Math.sqrt(dx * dx + dz * dz)) / mob.getScale();
        prevSpeed = speed;
        speed += (v - speed) * 0.45F;
        prevWalk = walkPhase;
        prevRun = runPhase;
        prevQuad = quadPhase;
        prevCreep = creepPhase;
        walkPhase += speed / (46 / 16F);
        runPhase += Math.max(speed, 0.05F) / (64.6F / 16F);
        quadPhase += Math.max(speed, 0.05F) / (73 / 16F);
        creepPhase += speed / (36 / 16F);

        prevLookYaw = lookYaw;
        prevLookPitch = lookPitch;
        prevStare = stare;
        float look = dying
            ? 0
            : switch (state) {
                  case ROAM -> 1;
                  case CHASE, QUAD -> 0.75F;
                  case PEEK -> 0.45F;
                  case RISE, STUMBLE, SCREAM -> 0.35F;
                  default -> 0;
              };
        lookYaw += (Math.clamp(Mth.wrapDegrees(mob.yHeadRot - mob.yBodyRot), -70, 70) * look - lookYaw) * 0.35F;
        lookPitch += (Math.clamp(mob.getXRot(), -45, 40) * look - lookPitch) * 0.3F;
        boolean near = mob.watched() != null && mob.watched().distanceToSqr(mob) < 900;
        stare += ((state == WailmawState.ROAM && near && speed < 0.02F ? 1 : 0) - stare) * 0.12F;

        for (int i = overlays.size() - 1; i >= 0; i--) {
            Overlay o = overlays.get(i);
            o.prevTime = o.time;
            o.time += DT;
            if (o.prevTime >= o.clip.length) {
                overlays.remove(i);
            }
        }
        if (mob.hurtTime > hurtSeen && !dying) {
            play("hurt", true, null, 0.02F, 0.12F);
        }
        hurtSeen = mob.hurtTime;
        markers(state, dying);
    }

    private void play(String name, boolean additive, boolean[] mask, float in, float out) {
        RigClip c = clip(name);
        if (c != null) {
            overlays.add(new Overlay(c, additive, mask, in, out));
        }
    }

    @Override
    public void event(byte id) {
        if (!ready()) {
            return;
        }
        switch (id) {
            case WailmawEntity.EVENT_CRY -> play("cry", true, null, 0.05F, 0.2F);
            case WailmawEntity.EVENT_CLAW_RIGHT -> play("claw_right", false, upper, 0.1F, 0.2F);
            case WailmawEntity.EVENT_CLAW_LEFT -> play("claw_left", false, upper, 0.1F, 0.2F);
            case WailmawEntity.EVENT_BITE -> play("bite", false, upper, 0.1F, 0.22F);
            case WailmawEntity.EVENT_QUAD_BITE -> play("quad_bite", false, neck, 0.1F, 0.22F);
            case WailmawEntity.EVENT_SMASH -> play("smash", false, upper, 0.08F, 0.2F);
            case WailmawEntity.EVENT_LOOK -> play("look_around", false, null, 0.4F, 0.5F);
        }
    }

    private void markers(WailmawState state, boolean dying) {
        Layer top = layers.getLast();
        if (dying) {
            crossed(clip("death"), top.prevTime, top.time, false);
            return;
        }
        switch (state) {
            case ROAM -> {
                if (speed > 0.012F) {
                    crossed(clip("walk"), prevWalk, walkPhase, true);
                }
            }
            case CHASE -> {
                if (speed > 0.06F) {
                    crossed(clip("run"), prevRun, runPhase, true);
                }
            }
            case QUAD -> {
                if (speed > 0.14F) {
                    crossed(clip("quad_gallop"), prevQuad, quadPhase, true);
                } else if (speed > 0.015F) {
                    crossed(clip("quad_creep"), prevCreep, creepPhase, true);
                }
            }
            case SCREAM -> crossed(clip("scream"), top.prevTime, top.time, false);
            case STUMBLE -> crossed(clip("stumble"), top.prevTime, top.time, false);
        }
    }

    private void crossed(@Nullable RigClip c, float from, float to, boolean cycles) {
        if (c == null) {
            return;
        }
        for (RigClip.Marker m : c.markers) {
            float t = cycles ? m.time() / c.length : m.time();
            boolean hit = cycles ? Mth.floor(to - t) > Mth.floor(from - t) : from < t && to >= t;
            if (hit) {
                mark(m.name());
            }
        }
    }

    private void mark(String name) {
        switch (name) {
            case "step_heavy" -> step(ModContent.STEP_HEAVY.get(), 1.5F, 1.0F, 0.55F, 16, 8);
            case "step_drag" -> step(ModContent.STEP_DRAG.get(), 1.1F, 1.0F, 0, 0, 5);
            case "step_soft" -> step(ModContent.STEP_CLAW.get(), 0.7F, 0.8F, 0.12F, 8, 3);
            case "step_claw" -> step(ModContent.STEP_CLAW.get(), 0.9F, 1.0F, 0, 0, 3);
            case "step_run" -> step(ModContent.STEP_RUN.get(), 1.8F, 0.95F, 0.5F, 13, 9);
            case "step_quad" -> step(ModContent.STEP_RUN.get(), 1.3F, 1.12F, 0.32F, 12, 6);
            case "scream" -> WailmawClient.shake(mob.position(), 3.2F, 26, 34);
            case "crash", "fall" -> {
                step(ModContent.STEP_HEAVY.get(), 1.6F, 0.85F, 1.1F, 16, 26);
            }
            case "knee" -> step(ModContent.STEP_HEAVY.get(), 1.2F, 0.95F, 0.6F, 14, 14);
        }
    }

    private void step(SoundEvent sound, float volume, float pitch, float shake, float reach, int dust) {
        Level level = mob.level();
        level.playLocalSound(
            mob.getX(),
            mob.getY(),
            mob.getZ(),
            sound,
            SoundSource.HOSTILE,
            volume,
            pitch * (0.93F + mob.getRandom().nextFloat() * 0.14F),
            false
        );
        if (shake > 0) {
            WailmawClient.shake(mob.position(), shake, reach, 7);
        }
        BlockPos below = BlockPos.containing(mob.getX(), mob.getY() - 0.2, mob.getZ());
        BlockState ground = level.getBlockState(below);
        if (ground.getRenderShape() != RenderShape.INVISIBLE && mob.onGround()) {
            for (int i = 0; i < dust; i++) {
                level.addParticle(
                    new BlockParticleOption(ParticleTypes.BLOCK, ground),
                    mob.getRandomX(0.9),
                    mob.getY() + 0.05,
                    mob.getRandomZ(0.9),
                    (mob.getRandom().nextFloat() - 0.5) * 0.2,
                    0.12,
                    (mob.getRandom().nextFloat() - 0.5) * 0.2
                );
            }
        }
    }

    private void sample(String name, float time, RigPose out) {
        RigClip c = clip(name);
        if (c != null) {
            c.sample(time, out);
        }
    }

    private void phase(String name, float phase, RigPose out) {
        RigClip c = clip(name);
        if (c != null) {
            c.sample((phase - Mth.floor(phase)) * c.length, out);
        }
    }

    private static float ramp(float v, float lo, float hi) {
        float t = Math.clamp((v - lo) / (hi - lo), 0, 1);
        return t * t * (3 - 2 * t);
    }

    private void base(Layer l, float pt, RigPose out) {
        float t = Mth.lerp(pt, l.prevTime, l.time);
        float v = Mth.lerp(pt, prevSpeed, speed);
        float clock = Mth.lerp(pt, prevClock, this.clock);
        if (l.dying) {
            sample("death", t, out);
            return;
        }
        switch (l.state) {
            case ROAM -> {
                sample("idle", clock, out);
                float w = ramp(v, 0.004F, 0.035F);
                if (w > 0) {
                    phase("walk", Mth.lerp(pt, prevWalk, walkPhase), b);
                    out.blend(b, w, null);
                }
            }
            case PEEK, HIDE -> {
                boolean peek = l.state == WailmawState.PEEK;
                float low = mob.crouch();
                sample(peek ? (low > 1 ? "peek_low" : "peek_high") : "hide_high", clock, out);
                if (low > 0) {
                    sample(peek ? (low > 1 ? "peek_ground" : "peek_low") : "hide_low", clock, b);
                    out.blend(b, peek && low > 1 ? low - 1 : Math.min(low, 1), null);
                }
                if (mob.peeksLeft()) {
                    out.mirror(b);
                    out.set(b);
                }
                if (peek) {
                    out.pos[0].x += (mob.peeksLeft() ? -1 : 1) * (mob.trunk() - 0.5F);
                } else {
                    out.scale[0].x *= 0.84F;
                }
            }
            case SCREAM -> sample("scream", t, out);
            case CHASE -> {
                sample("idle", clock * 1.6F, out);
                phase("run", Mth.lerp(pt, prevRun, runPhase), b);
                out.blend(b, ramp(v, 0.01F, 0.09F), null);
            }
            case STUMBLE -> sample("stumble", t, out);
            case QUAD -> {
                sample("quad_idle", clock, out);
                float creep = ramp(v, 0.004F, 0.04F);
                float gallop = ramp(v, 0.10F, 0.19F);
                if (creep > 0 && gallop < 1) {
                    phase("quad_creep", Mth.lerp(pt, prevCreep, creepPhase), b);
                    out.blend(b, creep, null);
                }
                if (gallop > 0) {
                    phase("quad_gallop", Mth.lerp(pt, prevQuad, quadPhase), b);
                    out.blend(b, gallop, null);
                }
            }
            case RISE -> sample("rise", t, out);
            case POUNCE -> sample("pounce", t, out);
            case FEED -> sample("feed", clock, out);
            case DAWN -> sample("dawn", t, out);
        }
    }

    public boolean evaluate(float pt, float bodyYaw, Matrix4f[] out) {
        if (!ready() || layers.isEmpty()) {
            return false;
        }
        RigModel m = model;
        base(layers.getFirst(), pt, pose);
        for (int i = 1; i < layers.size(); i++) {
            Layer l = layers.get(i);
            float w = Mth.lerp(pt, l.prevWeight, l.weight);
            base(l, pt, a);
            pose.blend(a, w * w * (3 - 2 * w), null);
        }
        for (Overlay o : overlays) {
            float t = Mth.lerp(pt, o.prevTime, o.time);
            float w = o.weight(t);
            if (w > 0) {
                o.clip.sample(t, a);
                if (o.additive) {
                    pose.add(a, o.clip, w);
                } else {
                    pose.blend(a, w * w * (3 - 2 * w), o.mask);
                }
            }
        }
        boolean dying = layers.getLast().dying;
        eyes(pt, dying);

        float yaw = Mth.lerp(pt, prevLookYaw, lookYaw);
        float st = Mth.lerp(pt, prevStare, stare);
        float pitch = -Mth.lerp(pt, prevLookPitch, lookPitch) + st * 20;
        Quaternionf turn = new Quaternionf();
        for (int i = 0; i < m.size(); i++) {
            int p = m.parent[i];
            if (model.names[i].startsWith("moss_")) {
                continue;
            }
            pose.bone(i, p < 0 ? null : out[p], out[i]);
            float share = i == neck1 ? 0.25F : i == neck2 ? 0.25F : i == head ? 0.5F : 0;
            if (share > 0 && (Math.abs(yaw) > 0.05F || Math.abs(pitch) > 0.05F)) {
                // body space, otherwise left and right flip when the neck is bent
                float x = m.pivot[i * 3];
                float y = m.pivot[i * 3 + 1];
                float z = m.pivot[i * 3 + 2];
                Vector3f joint = out[i].transformPosition(x, y, z, new Vector3f());
                turn.rotationYXZ(-yaw * share * Mth.DEG_TO_RAD, pitch * share * Mth.DEG_TO_RAD, 0);
                out[i].set(
                    new Matrix4f().translation(joint).rotate(turn).translate(-joint.x, -joint.y, -joint.z).mul(out[i])
                );
            }
        }
        swing(pt, bodyYaw, out);
        return true;
    }

    private void eyes(float pt, boolean dying) {
        int l = model.bone("eye_L");
        int r = model.bone("eye_R");
        if (l < 0 || r < 0) {
            return;
        }
        float t = mob.tickCount + pt;
        float s = 1 + 0.06F * Mth.sin(t * 0.35F);
        float blink = t % 97;
        if (blink < 3) {
            s *= Math.abs(blink - 1.5F) / 1.5F;
        }
        if (dying) {
            float d = mob.deathTime + pt;
            s = d < 40 ? 1 : d < 66 ? (Mth.sin(d * 2.1F) > 0.2F ? 0.8F : 0.05F) : 0.0F;
        }
        pose.scale[l].set(Math.max(s, 0.01F));
        pose.scale[r].set(Math.max(s, 0.01F));
    }

    private void swing(float pt, float bodyYaw, Matrix4f[] out) {
        float now = mob.tickCount + pt;
        float dt = lastFrame < 0 ? 0 : (now - lastFrame) / 20F;
        lastFrame = now;
        boolean reset = dt < 0 || dt > 0.4F,
            again = dt == 0; // shader packs draw the same frame twice
        double ox = Mth.lerp((double) pt, mob.xOld, mob.getX());
        double oy = Mth.lerp((double) pt, mob.yOld, mob.getY());
        double oz = Mth.lerp((double) pt, mob.zOld, mob.getZ());
        Quaternionf toWorld = new Quaternionf().rotationY((180 - bodyYaw) * Mth.DEG_TO_RAD),
            toBody = toWorld.conjugate(new Quaternionf());
        Vector3f base = new Vector3f();
        Vector3f dir = new Vector3f();
        Vector3f down = new Vector3f(0, -1, 0);
        // relative to a nearby origin, floats get too rough far out
        double rx = Math.floor(ox / 64) * 64;
        double ry = Math.floor(oy / 64) * 64;
        double rz = Math.floor(oz / 64) * 64;
        for (Strand s : strands) {
            int i = s.bone;
            int p = model.parent[i];
            out[p].transformPosition(model.pivot[i * 3], model.pivot[i * 3 + 1], model.pivot[i * 3 + 2], base);
            Vector3f joint = new Vector3f(base);
            toWorld.transform(base).add((float) (ox - rx), (float) (oy - ry), (float) (oz - rz));
            if (s.fresh || reset || s.tip.distanceSquared(base) > 4) {
                s.tip.set(base).add(0, -s.length, 0);
                s.vel.zero();
                s.fresh = false;
            } else if (!again) {
                int steps = Math.max(1, Mth.ceil(dt / 0.012F));
                float h = dt / steps;
                for (int k = 0; k < steps; k++) {
                    s.vel.y -= 16 * h;
                    s.vel.mul(1 - Math.min(0.9F, 3.2F * h));
                    Vector3f before = new Vector3f(s.tip);
                    s.tip.fma(h, s.vel);
                    dir.set(s.tip).sub(base);
                    float len = Math.max(dir.length(), 1.0E-4F);
                    s.tip.set(base).fma(s.length / len, dir);
                    s.vel.set(s.tip).sub(before).div(h);
                }
            }
            dir.set(s.tip).sub(base).normalize();
            toBody.transform(dir);
            Quaternionf q = new Quaternionf().rotationTo(down, dir);
            out[i]
                .translation(joint)
                .rotate(q)
                .translate(-model.pivot[i * 3], -model.pivot[i * 3 + 1], -model.pivot[i * 3 + 2]);
        }
    }

    @Nullable
    public RigModel model() {
        return ready() ? model : null;
    }
}
