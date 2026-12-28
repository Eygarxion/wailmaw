package com.wailmaw.client;

import com.wailmaw.client.rig.RigAssets;
import com.wailmaw.client.rig.RigClip;
import com.wailmaw.client.rig.RigModel;
import com.wailmaw.client.rig.RigPose;
import com.wailmaw.entity.Ledge;
import com.wailmaw.entity.WailmawEntity;
import com.wailmaw.entity.WailmawState;
import com.wailmaw.entity.Water;
import com.wailmaw.registry.ModContent;
import java.util.ArrayList;
import java.util.List;
import javax.annotation.Nullable;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.core.particles.BlockParticleOption;
import net.minecraft.core.particles.ParticleTypes;
import net.minecraft.sounds.SoundEvent;
import net.minecraft.sounds.SoundSource;
import net.minecraft.tags.BlockTags;
import net.minecraft.util.Mth;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.RenderShape;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.phys.shapes.Shapes;
import org.joml.Matrix4f;
import org.joml.Quaternionf;
import org.joml.Vector3f;

// steps are fired from tick(), not from rendering, so you hear them with your back turned too
public final class WailmawAnimator implements WailmawEntity.ClientBrain {

    private static final float DT = 1 / 20F;
    private static final String[] PEEKS = { "peek_high", "peek_low", "peek_ground" };
    private static final String[] HIDES = { "hide_high", "hide_low", "hide_ground" };
    private final WailmawEntity mob;
    private int generation = -1;
    private RigModel model;

    private static final class Layer {

        final WailmawState state;
        final boolean dying;
        final boolean swims;
        final float fade;
        float time;
        float prevTime;
        float weight;
        float prevWeight;

        Layer(WailmawState state, boolean dying, boolean swims, float fade, float weight) {
            this.state = state;
            this.dying = dying;
            this.swims = swims;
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
    private float wadePhase;
    private float prevWade;
    private float plungePhase;
    private float prevPlunge;
    private float swimPhase;
    private float prevSwim;
    private float glidePhase;
    private float prevGlide;
    // how deep it stands in water, 0 dry, 1 up to the knees
    private float wet;
    private float prevWet;
    private float low;
    private float prevLow;
    // of the whole body, for diving and for slopes
    private float tilt;
    private float prevTilt;
    private float lift;
    private float prevLift;

    @Nullable
    private Water water;

    @Nullable
    private Ledge ledge;

    // time in the climb animation, it depends on where the body is at the wall, and how much of it shows
    private float climb;
    private float prevClimb;
    private float grip;
    private float prevGrip;
    private int drips;

    private float clock;
    private float prevClock;
    private float lookYaw;
    private float prevLookYaw;
    private float lookPitch;
    private float prevLookPitch;
    private float stare;
    private float prevStare;
    private int hurtSeen;

    private RigPose pose, a, b, c;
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
                c = new RigPose(model);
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
            case QUAD, CHASE, SNEAK -> 0.25F;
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
        boolean swims = mob.swims();
        Layer top = layers.isEmpty() ? null : layers.getLast();
        if (top == null) {
            layers.add(new Layer(state, dying, swims, 1, 1));
            low = mob.crouch();
        } else if (top.state != state || top.dying != dying || top.swims != swims) {
            float fade = dying ? 0.2F : fade(top.state, state);
            if (!dying && top.swims != swims) {
                fade = state == WailmawState.ROAM ? 0.7F : 0.3F;
                if (swims) {
                    grip = 0;
                } else if (grip > 0.5F) {
                    low = mob.crouch(); // it is on all fours already
                } else {
                    play("rise", false, null, 0.14F, 0.35F);
                }
            }
            layers.add(new Layer(state, dying, swims, fade, 0));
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
        prevWade = wadePhase;
        prevPlunge = plungePhase;
        prevSwim = swimPhase;
        prevGlide = glidePhase;
        walkPhase += speed / (46 / 16F);
        runPhase += Math.max(speed, 0.05F) / (64.6F / 16F);
        quadPhase += Math.max(speed, 0.05F) / (73 / 16F);
        creepPhase += speed / (36 / 16F);
        wadePhase += speed / (40 / 16F);
        plungePhase += Math.max(speed, 0.05F) / (60 / 16F);
        swimPhase += Math.max(speed, 0.1F) / (84 / 16F);
        glidePhase += Math.max(speed, 0.02F) / (52 / 16F);

        water = Water.at(mob.level(), mob.position());
        prevWet = wet;
        prevLow = low;
        prevTilt = tilt;
        prevLift = lift;
        float depth = water == null || swims ? 0 : (float) (water.surface() - mob.getY());
        wet += (Math.clamp((depth - 0.2F) / 0.5F, 0, 1) - wet) * 0.25F;
        low += Math.clamp(mob.crouch() - low, -0.09F, 0.13F);
        double dy = mob.getY() - mob.yo;
        float angle = 0;
        float height = 0;
        climbing(swims);
        if (swims && !dying && grip == 0 && Math.abs(dy) > 0.02) {
            angle = Math.clamp((float) Mth.atan2(dy, Math.max(v, 0.08F)) * Mth.RAD_TO_DEG, -50, 40);
        } else if (!swims && !dying && mob.onAllFours()) {
            double front = ground(1.9);
            double back = ground(-1.7);
            angle = (float) Mth.atan2(front - back, 3.6) * Mth.RAD_TO_DEG;
            height = (float) (front + back) / 2;
        }
        tilt += (angle - tilt) * 0.15F;
        lift += (height - lift) * 0.15F;

        prevLookYaw = lookYaw;
        prevLookPitch = lookPitch;
        prevStare = stare;
        float look = dying
            ? 0
            : switch (state) {
                  case ROAM, SNEAK -> mob.crouch() >= 1 ? 0.4F : 1;
                  case CHASE, QUAD -> 0.75F;
                  case PEEK -> 0.45F;
                  case RISE, STUMBLE, SCREAM -> 0.35F;
                  default -> 0;
              };
        lookYaw += (Math.clamp(Mth.wrapDegrees(mob.yHeadRot - mob.yBodyRot), -70, 70) * look - lookYaw) * 0.35F;
        lookPitch += (Math.clamp(mob.getXRot(), -45, 40) * look - lookPitch) * 0.3F;
        boolean near = mob.watched() != null && mob.watched().distanceToSqr(mob) < 900;
        boolean stands = state.walking() && speed < 0.02F && mob.crouch() == 0;
        stare += ((stands && near ? 1 : 0) - stare) * 0.12F;

        drip(swims);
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

    private void climbing(boolean swims) {
        prevClimb = climb;
        prevGrip = grip;
        Ledge now = mob.ledge();
        boolean starts = now != null && ledge == null;
        if (now != null || swims) {
            ledge = now;
        }
        if (ledge == null) {
            grip = Math.max(0, grip - 0.15F);
            return;
        }
        float away = (float) ledge.away(mob.position());
        float rise = Math.clamp((float) (ledge.top() - mob.getY()) / 3.375F, 0, 1);
        climb = 1.35F * (1 - rise) + 0.65F * Math.clamp((0.46F - away) / 0.96F, 0, 1);
        grip = Math.max(grip, ramp(-away, -1.6F, -0.55F));
        if (starts) {
            prevClimb = climb;
        }
        if (prevGrip < 0.5F && grip >= 0.5F) {
            mark("step_claw");
            spray(0.5, 0, 30, 0.6);
        }
    }

    private void drip(boolean swims) {
        if (swims) {
            drips = 90;
        } else if (drips > 0) {
            drips--;
            var random = mob.getRandom();
            double height = mob.onAllFours() ? 2.2 : 4;
            for (int i = 0; i < 3; i++) {
                if (random.nextInt(90) < drips) {
                    double y = mob.getY() + random.nextDouble() * height;
                    mob.level().addParticle(
                        ParticleTypes.FALLING_WATER,
                        mob.getRandomX(1.3),
                        y,
                        mob.getRandomZ(1.3),
                        0,
                        0,
                        0
                    );
                }
            }
        }
    }

    // height of the ground some blocks ahead, relative to its feet
    private double ground(double ahead) {
        float yaw = mob.yBodyRot * Mth.DEG_TO_RAD;
        double x = mob.getX() - Mth.sin(yaw) * ahead;
        double z = mob.getZ() + Mth.cos(yaw) * ahead;
        BlockPos.MutableBlockPos p = BlockPos.containing(x, mob.getY() + 2.6, z).mutable();
        for (int i = 0; i < 6; i++) {
            BlockState state = mob.level().getBlockState(p);
            var shape = state.is(BlockTags.LEAVES) ? Shapes.empty() : state.getCollisionShape(mob.level(), p);
            if (!shape.isEmpty()) {
                double top = p.getY() + shape.max(Direction.Axis.Y) - mob.getY();
                return i == 0 ? 0 : Math.clamp(top, -2.2, 2.2); // the first one is a wall
            }
            if (!state.getFluidState().isEmpty()) {
                break;
            }
            p.move(Direction.DOWN);
        }
        return 0; // an edge, not a slope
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
            case WailmawEntity.EVENT_CLAW_RIGHT -> attack("claw_right", upper);
            case WailmawEntity.EVENT_CLAW_LEFT -> attack("claw_left", upper);
            case WailmawEntity.EVENT_BITE -> attack("bite", mob.swims() ? neck : upper);
            case WailmawEntity.EVENT_QUAD_BITE -> play("quad_bite", false, neck, 0.1F, 0.22F);
            case WailmawEntity.EVENT_SMASH -> play("smash", false, upper, 0.08F, 0.2F);
            case WailmawEntity.EVENT_LOOK -> {
                if (!mob.swims() && mob.crouch() == 0) {
                    play("look_around", false, null, 0.4F, 0.5F);
                }
            }
            case WailmawEntity.EVENT_SNAP -> play("snap", true, null, 0.05F, 0.15F);
        }
    }

    private void attack(String name, boolean[] mask) {
        play(mob.swims() ? "swim_" + name : name, false, mask, 0.1F, 0.2F);
    }

    private void markers(WailmawState state, boolean dying) {
        Layer top = layers.getLast();
        if (dying) {
            crossed(clip(top.swims ? "swim_death" : "death"), top.prevTime, top.time, false);
            return;
        }
        if (top.swims) {
            if (grip > 0.5F) {
                crossed(clip("climb"), prevClimb, climb, false);
            } else if (state == WailmawState.SCREAM) {
                crossed(clip("swim_scream"), top.prevTime, top.time, false);
            } else if (state == WailmawState.ROAM ? speed > 0.02F : speed > 0.07F) {
                boolean roams = state == WailmawState.ROAM;
                crossed(
                    clip(roams ? "swim_slow" : "swim"),
                    roams ? prevGlide : prevSwim,
                    roams ? glidePhase : swimPhase,
                    true
                );
            } else {
                crossed(clip("swim_idle"), prevClock / 3.2F, clock / 3.2F, true);
            }
            return;
        }
        switch (state) {
            case ROAM -> {
                if (speed > 0.012F) {
                    if (wet > 0.5F) {
                        crossed(clip("wade"), prevWade, wadePhase, true);
                    } else if (low >= 1) {
                        crossed(clip("crawl"), prevCreep, creepPhase, true);
                    } else {
                        crossed(clip("walk"), prevWalk, walkPhase, true);
                    }
                }
            }
            case SNEAK -> {
                if (speed > 0.06F && low >= 1) {
                    crossed(clip("quad_gallop"), prevQuad, quadPhase, true);
                } else if (speed > 0.06F) {
                    crossed(clip("run"), prevRun, runPhase, true);
                }
            }
            case CHASE -> {
                if (speed > 0.06F) {
                    if (wet > 0.5F) {
                        crossed(clip("wade_run"), prevPlunge, plungePhase, true);
                    } else {
                        crossed(clip("run"), prevRun, runPhase, true);
                    }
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
            case "wade" -> {
                sound(ModContent.WADE.get(), 1.0F, 0.92F);
                spray(0, 0, 12, 0.5);
            }
            case "plunge" -> {
                sound(ModContent.WADE.get(), 1.8F, 1.05F);
                spray(-0.4, 0, 30, 0.7);
                WailmawClient.shake(mob.position(), 0.35F, 12, 8);
            }
            case "stroke_right", "stroke_left" -> {
                sound(ModContent.SWIM.get(), 1.7F, 1.0F);
                spray(2.8, name.equals("stroke_right") ? 0.55 : -0.55, 16, 0.3);
            }
            case "kick" -> spray(-3.5, 0, 9, 0.4);
            case "ripple" -> {
                sound(ModContent.SWIM.get(), 0.45F, 0.8F);
                spray(1.6, 0, 3, 0.7);
            }
            case "burst" -> {
                sound(ModContent.SPLASH.get(), 2.0F, 0.95F);
                spray(0, 0, 60, 0.9);
            }
        }
    }

    @Override
    public void splash(double hard) {
        water = Water.at(mob.level(), mob.position());
        spray(0, 0, (int) Math.min(70, 8 + hard * 120), 0.8);
    }

    // drops and foam on the surface, some blocks ahead and to the right of its middle
    private void spray(double ahead, double right, int count, double spread) {
        if (water == null) {
            return;
        }
        float yaw = mob.yBodyRot * Mth.DEG_TO_RAD;
        double x = mob.getX() - Mth.sin(yaw) * ahead - Mth.cos(yaw) * right;
        double z = mob.getZ() + Mth.cos(yaw) * ahead - Mth.sin(yaw) * right;
        var random = mob.getRandom();
        for (int i = 0; i < count; i++) {
            double px = x + random.nextGaussian() * spread;
            double pz = z + random.nextGaussian() * spread;
            mob.level().addParticle(ParticleTypes.SPLASH, px, water.surface() + 0.05, pz, 0, 0.1, 0);
            if (i % 3 == 0) {
                double vx = (px - x) * 0.05;
                double vz = (pz - z) * 0.05;
                mob.level().addParticle(ParticleTypes.FISHING, px, water.surface() + 0.02, pz, vx, 0.01, vz);
                mob.level().addParticle(ParticleTypes.BUBBLE, px, water.surface() - 0.3, pz, vx, 0, vz);
            }
        }
    }

    private void sound(SoundEvent sound, float volume, float pitch) {
        pitch *= 0.93F + mob.getRandom().nextFloat() * 0.14F;
        mob.level().playLocalSound(
            mob.getX(),
            mob.getY(),
            mob.getZ(),
            sound,
            SoundSource.HOSTILE,
            volume,
            pitch,
            false
        );
    }

    private void step(SoundEvent sound, float volume, float pitch, float shake, float reach, int dust) {
        Level level = mob.level();
        boolean quiet = mob.getState() == WailmawState.SNEAK;
        sound(sound, quiet ? volume * 0.6F : volume, pitch);
        if (shake > 0 && !quiet) {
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
            sample(l.swims ? "swim_death" : "death", t, out);
            return;
        }
        if (l.swims) {
            swimming(l.state, t, v, clock, pt, out);
            return;
        }
        float low = Mth.lerp(pt, prevLow, this.low);
        float wet = Mth.lerp(pt, prevWet, this.wet);
        switch (l.state) {
            case ROAM -> {
                sample("idle", clock, out);
                float w = ramp(v, 0.004F, 0.035F);
                if (w > 0) {
                    phase("walk", Mth.lerp(pt, prevWalk, walkPhase), b);
                    if (wet > 0.01F) {
                        phase("wade", Mth.lerp(pt, prevWade, wadePhase), c);
                        b.blend(c, wet, null);
                    }
                    out.blend(b, w, null);
                }
                if (low > 0) {
                    underBranches(low, w, clock, "quad_creep", pt, out);
                }
            }
            case SNEAK -> {
                sample("idle", clock, out);
                phase("run", Mth.lerp(pt, prevRun, runPhase), b);
                float w = ramp(v, 0.01F, 0.09F);
                out.blend(b, w, null);
                if (low > 0) {
                    underBranches(low, w, clock, "quad_gallop", pt, out);
                }
            }
            case PEEK, HIDE -> {
                boolean peek = l.state == WailmawState.PEEK;
                String[] poses = peek ? PEEKS : HIDES;
                int i = low >= 1 ? 1 : 0;
                sample(poses[i], clock, out);
                if (low > i) {
                    sample(poses[i + 1], clock, b);
                    out.blend(b, low - i, null);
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
                if (wet > 0.01F) {
                    phase("wade_run", Mth.lerp(pt, prevPlunge, plungePhase), c);
                    b.blend(c, wet, null);
                }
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

    // 0.5: head down, 1: on all fours, 2: on its belly
    private void underBranches(float low, float moving, float clock, String gait, float pt, RigPose out) {
        RigClip duck = clip("duck");
        if (low < 1 && duck != null) {
            duck.sample(0, b);
            out.add(b, duck, Math.min(1, low * 2));
        }
        if (low > 0.5F && low < 2) {
            boolean creeps = gait.equals("quad_creep");
            sample("quad_idle", clock, b);
            phase(gait, creeps ? Mth.lerp(pt, prevCreep, creepPhase) : Mth.lerp(pt, prevQuad, quadPhase), c);
            b.blend(c, moving, null);
            out.blend(b, ramp(low, 0.5F, 1), null);
        }
        if (low > 1) {
            sample("crawl_idle", clock, b);
            phase("crawl", Mth.lerp(pt, prevCreep, creepPhase), c);
            b.blend(c, moving, null);
            out.blend(b, ramp(low, 1, 2), null);
        }
    }

    private void swimming(WailmawState state, float t, float v, float clock, float pt, RigPose out) {
        if (state == WailmawState.SCREAM) {
            sample("swim_scream", t, out);
            return;
        }
        sample("swim_idle", clock, out);
        if (state == WailmawState.ROAM) {
            phase("swim_slow", Mth.lerp(pt, prevGlide, glidePhase), b);
            out.blend(b, ramp(v, 0.006F, 0.04F), null);
        } else if (state == WailmawState.DAWN) {
            float k = Math.clamp(t / 3.2F, 0, 1);
            out.pos[0].y -= 4.6F * k * k;
        } else {
            // near the ground there is no room for the legs
            float flat = water == null ? 0 : ramp((float) (mob.getY() - water.ground()), 1.5F, 0.9F);
            phase("swim", Mth.lerp(pt, prevSwim, swimPhase), b);
            out.blend(b, Math.max(flat, ramp(v, 0.03F, 0.12F)), null);
        }
        float hands = Mth.lerp(pt, prevGrip, grip);
        if (hands > 0) {
            sample("climb", Mth.lerp(pt, prevClimb, climb), b);
            out.blend(b, hands, null);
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
        pose.pos[0].y += Mth.lerp(pt, prevLift, lift);
        tilt(Mth.lerp(pt, prevTilt, tilt));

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

    // the whole body, around its middle. up is positive
    private void tilt(float degrees) {
        if (Math.abs(degrees) > 0.1F) {
            float x = degrees * Mth.DEG_TO_RAD;
            Vector3f middle = new Vector3f(0, 1.15F, 0.2F);
            pose.rot[0].rotateLocalX(x);
            pose.pos[0].rotateX(x).add(middle).sub(new Vector3f(middle).rotateX(x));
        }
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
                boolean floats = water != null && s.tip.y + ry < water.surface();
                for (int k = 0; k < steps; k++) {
                    s.vel.y += (floats ? 3 : -16) * h;
                    s.vel.mul(1 - Math.min(0.9F, (floats ? 7 : 3.2F) * h));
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
