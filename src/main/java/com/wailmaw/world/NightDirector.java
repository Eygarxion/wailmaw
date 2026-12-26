package com.wailmaw.world;

import com.mojang.logging.LogUtils;
import com.wailmaw.WailmawConfig;
import com.wailmaw.entity.PetCorpseEntity;
import com.wailmaw.entity.WailmawEntity;
import com.wailmaw.entity.WailmawState;
import com.wailmaw.registry.ModContent;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import javax.annotation.Nullable;
import net.minecraft.core.BlockPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.sounds.SoundSource;
import net.minecraft.util.Mth;
import net.minecraft.util.RandomSource;
import net.minecraft.world.Difficulty;
import net.minecraft.world.damagesource.DamageSource;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.OwnableEntity;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.level.GameRules;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.levelgen.Heightmap;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.Vec3;
import net.neoforged.neoforge.common.NeoForge;
import net.neoforged.neoforge.event.entity.living.LivingDeathEvent;
import net.neoforged.neoforge.event.server.ServerStoppedEvent;
import net.neoforged.neoforge.event.tick.LevelTickEvent;
import org.slf4j.Logger;

public final class NightDirector {

    private static final Logger LOG = LogUtils.getLogger();
    private static final int NIGHT_START = 12542;
    private static final int NIGHT_END = 23150;
    private static final Map<UUID, Night> NIGHTS = new HashMap<>();
    private static final List<Entity> BODIES = new ArrayList<>();

    private static final class Night {

        long index = Long.MIN_VALUE;
        long last = Long.MIN_VALUE;
        boolean comes;
        boolean spawned;
        boolean rolled;
        boolean heard;
        boolean done;
        int delay;
        int tries;

        @Nullable
        UUID victim;
    }

    private NightDirector() {}

    public static void init() {
        NeoForge.EVENT_BUS.addListener((LevelTickEvent.Post e) -> {
            if (e.getLevel() instanceof ServerLevel level) {
                BODIES.forEach(Entity::discard);
                BODIES.clear();
                tick(level);
            }
        });
        NeoForge.EVENT_BUS.addListener((ServerStoppedEvent e) -> {
            NIGHTS.clear();
            BODIES.clear();
        });
        NeoForge.EVENT_BUS.addListener((LivingDeathEvent e) -> {
            LivingEntity dead = e.getEntity();
            if (
                dead.level() instanceof ServerLevel level &&
                e.getSource().getEntity() instanceof WailmawEntity killer &&
                PetCorpseEntity.isPet(dead)
            ) {
                PetCorpseEntity.leave(level, dead, killer);
            }
        });
    }

    // removed at the end of the tick, otherwise its drops are lost
    public static void clearAway(Entity body) {
        BODIES.add(body);
    }

    public static boolean isNight(Level level) {
        if (level.dimensionType().hasFixedTime() || !level.dimensionType().hasSkyLight()) {
            return false;
        }
        long t = Math.floorMod(level.getDayTime(), 24000L);
        return t >= NIGHT_START && t <= NIGHT_END;
    }

    public static Vec3 home(ServerLevel level, Player player) {
        if (
            player instanceof ServerPlayer sp &&
            sp.getRespawnPosition() != null &&
            sp.getRespawnDimension() == level.dimension() &&
            sp.getRespawnPosition().closerToCenterThan(player.position(), 72)
        ) {
            return Vec3.atBottomCenterOf(sp.getRespawnPosition());
        }
        return player.position();
    }

    private static void tick(ServerLevel level) {
        if (level.players().isEmpty() || level.getDifficulty() == Difficulty.PEACEFUL) {
            return;
        }
        boolean night = isNight(level);
        boolean slow = level.getGameTime() % 20 == 0;
        for (ServerPlayer p : List.copyOf(level.players())) {
            if (p.isSpectator() || !p.isAlive()) {
                continue;
            }
            Night n = NIGHTS.computeIfAbsent(p.getUUID(), u -> new Night());
            if (night && slow) {
                plan(level, p, n);
            } else if (!night && level.dimensionType().hasSkyLight() && !level.dimensionType().hasFixedTime()) {
                n.index = Long.MIN_VALUE; // "/time set night" always goes back to day 0, the day number alone is not enough
            }
            sleep(level, p, n, night);
        }
    }

    private static void plan(ServerLevel level, ServerPlayer p, Night n) {
        long total = level.getDayTime();
        long index = Math.floorDiv(total, 24000L);
        RandomSource r = level.getRandom();
        if (n.index != index || total < n.last) {
            // clock was turned back
            n.index = index;
            n.comes = r.nextDouble() < WailmawConfig.NIGHT_CHANCE.get();
            n.delay = 100 + r.nextInt(900);
            n.spawned = n.rolled = n.heard = n.done = false;
            n.victim = null;
            n.tries = 0;
        }
        n.last = total;
        long t = Math.floorMod(total, 24000L);
        if (
            n.comes &&
            !n.spawned &&
            t > NIGHT_START + n.delay &&
            t < 21500 &&
            n.tries < 90 &&
            level.getGameTime() % 40 == 0 &&
            (!p.isCreative() || WailmawConfig.CHASE_CREATIVE.get()) &&
            level.getGameRules().getBoolean(GameRules.RULE_DOMOBSPAWNING)
        ) {
            n.tries++;
            n.spawned = nearest(level, p, 110) != null || arrive(level, p, false) != null;
            if (!n.spawned && n.tries == 90) {
                LOG.info("Wailmaw: no suitable tree near {}, it stays away tonight", p.getScoreboardName());
            }
        }
    }

    @Nullable
    public static WailmawEntity nearest(ServerLevel level, Player p, double range) {
        WailmawEntity best = null;
        double bd = range * range;
        for (WailmawEntity w : level.getEntitiesOfClass(
            WailmawEntity.class,
            new AABB(p.blockPosition()).inflate(range, 96, range),
            e -> e.isAlive() && e.getState() != WailmawState.DAWN
        )) {
            double d = w.distanceToSqr(p);
            if (d < bd) {
                bd = d;
                best = w;
            }
        }
        return best;
    }

    @Nullable
    public static WailmawEntity arrive(ServerLevel level, ServerPlayer p, boolean atTree) {
        RandomSource r = level.getRandom();
        Vec3 home = home(level, p);
        int radius = WailmawConfig.SEARCH_RADIUS.get();
        TreeSpot tree = TreeFinder.find(level, p.position(), home, 13, radius, r, t -> true);
        if (tree == null) {
            tree = TreeFinder.find(level, p.position(), home, 13, radius * 1.6, r, t -> true);
        }
        if (tree == null) {
            return null;
        }
        Vec3 behind = tree.behind(level, p.position());
        if (behind == null) {
            return null;
        }
        Vec3 start = behind;
        boolean walk = false;
        for (int i = 0; i < 14 && !atTree && !walk; i++) {
            double a = tree.angleTo(p.position()) + Math.PI + (r.nextDouble() - 0.5) * 2.2;
            double d = 11 + r.nextDouble() * 12;
            int x = Mth.floor(tree.x() + Math.cos(a) * d);
            int z = Mth.floor(tree.z() + Math.sin(a) * d);
            if (
                !level.isLoaded(new BlockPos(x, tree.y(), z)) ||
                !level.isPositionEntityTicking(new BlockPos(x, tree.y(), z))
            ) {
                continue;
            }
            int y = level.getHeight(Heightmap.Types.MOTION_BLOCKING_NO_LEAVES, x, z);
            Vec3 v = new Vec3(x + 0.5, y, z + 0.5);
            if (
                Math.abs(y - tree.y()) < 7 &&
                level.getFluidState(new BlockPos(x, y - 1, z)).isEmpty() &&
                TreeSpot.free(level, v) &&
                !TreeFinder.clear(level, p.getEyePosition(), v.add(0, 3.4, 0))
            ) {
                start = v;
                walk = true;
            }
        }
        WailmawEntity w = ModContent.WAILMAW.get().create(level);
        if (w == null) {
            return null;
        }
        w.moveTo(start.x, start.y, start.z, r.nextFloat() * 360, 0);
        w.assign(p, tree);
        if (!level.addFreshEntity(w)) {
            return null;
        }
        LOG.debug("Wailmaw arrived at {} for {}", start, p.getScoreboardName());
        return w;
    }

    private static void sleep(ServerLevel level, ServerPlayer p, Night n, boolean night) {
        if (!p.isSleeping()) {
            if (n.victim != null && n.heard && !n.done) {
                take(level, p, n, true);
            }
            return;
        }
        int t = p.getSleepTimer();
        if (night && t >= 2 && !n.rolled) {
            plan(level, p, n);
            n.rolled = true;
            if (n.comes && !n.spawned) {
                n.spawned = nearest(level, p, 110) != null || arrive(level, p, true) != null;
            }
            if (
                nearest(level, p, 110) != null && level.getRandom().nextDouble() < WailmawConfig.PET_KILL_CHANCE.get()
            ) {
                LivingEntity pet = pickPet(level, p);
                n.victim = pet == null ? null : pet.getUUID();
            }
        }
        if (n.victim == null || n.done) {
            return;
        }
        if (!n.heard && t >= 14) {
            n.heard = true;
            Entity pet = level.getEntity(n.victim);
            Vec3 at = pet == null ? p.position() : pet.position();
            Vec3 to = at.subtract(p.position());
            Vec3 from = to.length() > 9 ? p.position().add(to.normalize().scale(9)) : at;
            level.playSound(null, from.x, from.y, from.z, ModContent.PET_TAKEN.get(), SoundSource.HOSTILE, 1.4F, 1);
        }
        if (t >= 90) {
            take(level, p, n, false);
        }
    }

    @Nullable
    private static LivingEntity pickPet(ServerLevel level, ServerPlayer p) {
        int r = WailmawConfig.PET_RADIUS.get();
        List<LivingEntity> pets = new ArrayList<>(
            level.getEntitiesOfClass(
                LivingEntity.class,
                new AABB(p.blockPosition()).inflate(r, 32, r),
                e -> e.isAlive() && PetCorpseEntity.isPet(e) && ((OwnableEntity) e).getOwner() == p
            )
        );
        if (pets.isEmpty()) {
            return null;
        }
        return pets.get(level.getRandom().nextInt(pets.size()));
    }

    private static void take(ServerLevel level, ServerPlayer p, Night n, boolean caught) {
        n.done = true;
        WailmawEntity w = nearest(level, p, 128);
        if (
            n.victim == null || w == null || !(level.getEntity(n.victim) instanceof LivingEntity pet) || !pet.isAlive()
        ) {
            return;
        }
        if (caught) {
            Vec3 body = pet.position();
            Vec3 stand = body;
            double from = level.getRandom().nextDouble() * Math.PI * 2;
            for (int i = 0; i < 12; i++) {
                Vec3 v = body.add(Math.cos(from + i * 0.52) * 1.75, 0, Math.sin(from + i * 0.52) * 1.75);
                BlockPos below = BlockPos.containing(v.x, v.y - 0.2, v.z);
                if (TreeSpot.free(level, v) && !level.getBlockState(below).getCollisionShape(level, below).isEmpty()) {
                    stand = v;
                    break;
                }
            }
            float yaw = (float) (Mth.atan2(body.z - stand.z, body.x - stand.x) * Mth.RAD_TO_DEG) - 90;
            w.moveTo(stand.x, stand.y, stand.z, yaw, 0);
            w.yBodyRot = w.yHeadRot = yaw;
        }
        pet.stopRiding();
        DamageSource source = w.mauling();
        pet.hurt(source, Float.MAX_VALUE);
        if (pet.isAlive()) {
            pet.setHealth(0);
            pet.die(source);
        }
        if (caught) {
            w.beginFeed();
        } else if (w.getState() == WailmawState.PEEK) {
            w.forceState(WailmawState.HIDE);
        }
    }
}
