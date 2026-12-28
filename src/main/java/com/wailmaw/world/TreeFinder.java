package com.wailmaw.world;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.function.Predicate;
import javax.annotation.Nullable;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.tags.BlockTags;
import net.minecraft.util.RandomSource;
import net.minecraft.world.level.ClipContext;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.chunk.LevelChunk;
import net.minecraft.world.level.levelgen.Heightmap;
import net.minecraft.world.phys.HitResult;
import net.minecraft.world.phys.Vec3;
import net.minecraft.world.phys.shapes.CollisionContext;

public final class TreeFinder {

    private TreeFinder() {}

    @Nullable
    public static TreeSpot find(
        ServerLevel level,
        Vec3 watched,
        Vec3 home,
        double min,
        double max,
        RandomSource random,
        Predicate<TreeSpot> allowed
    ) {
        List<Candidate> found = new ArrayList<>();
        for (TreeSpot spot : around(level, watched, min, max)) {
            if (allowed.test(spot)) {
                double score =
                    random.nextDouble() * 8 -
                    Math.abs(apart(spot, watched) - (min * 0.55 + max * 0.45)) * 0.35 -
                    apart(spot, home) * 0.12 -
                    spot.low() * 4 +
                    (spot.half() > 0.6 ? 5 : 0) -
                    Math.abs(spot.y() - watched.y) * 0.5;
                found.add(new Candidate(spot, score));
            }
        }
        found.sort((a, b) -> Double.compare(b.score, a.score));
        TreeSpot best = null;
        double bestScore = -1.0E9;
        for (Candidate c : found.subList(0, Math.min(40, found.size()))) {
            Vec3 stand = c.spot.behind(level, watched);
            if (stand == null) {
                continue;
            }
            int sight = sight(level, c.spot, stand, watched, home, random);
            double score = c.score + (sight < 0 ? -14 : sight * 4);
            if (score > bestScore) {
                bestScore = score;
                best = c.spot;
            }
        }
        return best;
    }

    // the quickest way out of somebody's sight: a tree close by, but not one next to him
    @Nullable
    public static TreeSpot cover(ServerLevel level, Vec3 me, Vec3 him, double reach, Predicate<Vec3> reachable) {
        double now = Math.sqrt(sq(me.x - him.x) + sq(me.z - him.z));
        List<Candidate> found = new ArrayList<>();
        for (TreeSpot spot : around(level, me, 0, reach)) {
            double gap = apart(spot, him);
            if (gap < Math.min(now + 2, 13)) {
                continue;
            }
            double way = apart(spot, me);
            // more than zero if it lies in his direction
            double towards =
                ((spot.x() - me.x) * (him.x - me.x) + (spot.z() - me.z) * (him.z - me.z)) / Math.max(1, now);
            double score = Math.min(gap, 24) * 0.3 - way - Math.max(0, towards) - spot.low() * 3;
            found.add(new Candidate(spot, score + (spot.half() > 0.6 ? 3 : 0)));
        }
        found.sort((a, b) -> Double.compare(b.score, a.score));
        int paths = 0;
        for (Candidate c : found) {
            Vec3 stand = c.spot.behind(level, him);
            if (stand == null) {
                continue;
            }
            if (reachable.test(stand)) {
                return c.spot;
            }
            if (++paths == 6) {
                break;
            }
        }
        return null;
    }

    private record Candidate(TreeSpot spot, double score) {}

    private static double apart(TreeSpot spot, Vec3 p) {
        return Math.sqrt(sq(spot.x() - p.x) + sq(spot.z() - p.z));
    }

    private static List<TreeSpot> around(ServerLevel level, Vec3 middle, double min, double max) {
        List<TreeSpot> trees = new ArrayList<>();
        Set<Long> seen = new HashSet<>();
        int mx = (int) Math.floor(middle.x);
        int mz = (int) Math.floor(middle.z);
        int r = (int) Math.ceil(max);
        int y = (int) Math.round(middle.y);
        for (int cx = (mx - r) >> 4; cx <= (mx + r) >> 4; cx++) {
            for (int cz = (mz - r) >> 4; cz <= (mz + r) >> 4; cz++) {
                LevelChunk chunk = level.getChunkSource().getChunkNow(cx, cz);
                if (chunk == null) {
                    continue;
                }
                for (int i = 0; i < 256; i++) {
                    int x = (cx << 4) + (i & 15);
                    int z = (cz << 4) + (i >> 4);
                    double d = Math.sqrt(sq(x + 0.5 - middle.x) + sq(z + 0.5 - middle.z));
                    if (d < min || d > max) {
                        continue;
                    }
                    // this heightmap skips leaves, so a tree gives its top log
                    int top = chunk.getHeight(Heightmap.Types.MOTION_BLOCKING_NO_LEAVES, x & 15, z & 15);
                    if (Math.abs(top - y) < 48 && log(chunk.getBlockState(new BlockPos(x, top, z)))) {
                        TreeSpot spot = probe(level, x, z, top, y, seen);
                        if (spot != null) {
                            trees.add(spot);
                        }
                    }
                }
            }
        }
        return trees;
    }

    private static int sight(
        ServerLevel level,
        TreeSpot spot,
        Vec3 stand,
        Vec3 watched,
        Vec3 home,
        RandomSource random
    ) {
        int best = -1;
        for (int s = 0; s < 2; s++) {
            boolean left = s == 1;
            double turn = left ? -0.9 : 0.9;
            if (spot.at(level, spot.angleTo(watched) + Math.PI + turn) == null) {
                continue;
            }
            Vec3 head = spot.head(stand, watched, left);
            int n = clear(level, head, watched.add(0, 1.6, 0)) ? 2 : 0;
            for (int i = 0; i < 3; i++) {
                Vec3 v = home.add((random.nextDouble() - 0.5) * 14, 0, (random.nextDouble() - 0.5) * 14);
                int y = level.getHeight(
                    Heightmap.Types.MOTION_BLOCKING_NO_LEAVES,
                    (int) Math.floor(v.x),
                    (int) Math.floor(v.z)
                );
                if (clear(level, head, new Vec3(v.x, y + 1.6, v.z))) {
                    n++;
                }
            }
            best = Math.max(best, n);
        }
        return best;
    }

    private static double sq(double v) {
        return v * v;
    }

    public static boolean clear(ServerLevel level, Vec3 a, Vec3 b) {
        return (
            level
                .clip(new ClipContext(a, b, ClipContext.Block.VISUAL, ClipContext.Fluid.NONE, CollisionContext.empty()))
                .getType() == HitResult.Type.MISS
        );
    }

    @Nullable
    private static TreeSpot probe(ServerLevel level, int x, int z, int top, int nearY, Set<Long> seen) {
        BlockPos.MutableBlockPos p = new BlockPos.MutableBlockPos(x, top, z);
        int base = top;
        while (top - base < 40 && log(level.getBlockState(p.set(x, base - 1, z)))) {
            base--;
        }
        int height = top - base + 1;
        if (height < 4 || Math.abs(base - nearY) > 14) {
            return null;
        }
        BlockState ground = level.getBlockState(p.set(x, base - 1, z));
        if (!ground.is(BlockTags.DIRT) && !ground.is(BlockTags.SAND) && !ground.isFaceSturdy(level, p, Direction.UP)) {
            return null;
        }
        double cx = x + 0.5;
        double cz = z + 0.5;
        double half = 0.5;
        int mid = base + 1;
        for (int sx = -1; sx <= 1 && half < 0.6; sx += 2) {
            for (int sz = -1; sz <= 1; sz += 2) {
                if (
                    log(level.getBlockState(p.set(x + sx, mid, z))) &&
                    log(level.getBlockState(p.set(x, mid, z + sz))) &&
                    log(level.getBlockState(p.set(x + sx, mid, z + sz)))
                ) {
                    cx = x + 0.5 + sx * 0.5;
                    cz = z + 0.5 + sz * 0.5;
                    half = 1.0;
                    break;
                }
            }
        }
        if (!seen.add(((long) Math.floor(cx * 2) << 32) ^ ((long) Math.floor(cz * 2) & 0xffffffffL))) {
            return null;
        }
        // logs next to it at chest height: cabin wall, not a tree
        int logs = 0;
        int leaves = 0;
        for (int dx = -3; dx <= 3; dx++) {
            for (int dz = -3; dz <= 3; dz++) {
                if (
                    Math.max(Math.abs(x + dx + 0.5 - cx), Math.abs(z + dz + 0.5 - cz)) > half + 0.1 &&
                    Math.abs(dx) < 3 &&
                    Math.abs(dz) < 3 &&
                    level.getBlockState(p.set(x + dx, mid, z + dz)).is(BlockTags.LOGS)
                ) {
                    logs++;
                }
                for (int dy = -1; dy <= 1; dy++) {
                    if (level.getBlockState(p.set(x + dx, top + dy, z + dz)).is(BlockTags.LEAVES)) {
                        leaves++;
                    }
                }
            }
        }
        if (logs > 2 || leaves < 8) {
            return null;
        }
        int room = 9;
        for (Direction d : Direction.Plane.HORIZONTAL) {
            int bx = (int) Math.floor(cx + d.getStepX() * (half + 0.6));
            int bz = (int) Math.floor(cz + d.getStepZ() * (half + 0.6));
            int free = 0;
            while (
                free < 6 &&
                level
                    .getBlockState(p.set(bx, base + free, bz))
                    .getCollisionShape(level, p)
                    .isEmpty()
            ) {
                free++;
            }
            if (free > 0) {
                room = Math.min(room, free);
            }
        }
        room = TreeSpot.room(level, cx, cz, base, room);
        if (room < 2) {
            return null;
        }
        return new TreeSpot(cx, cz, base, half, TreeSpot.crouch(room));
    }

    private static boolean log(BlockState s) {
        return s.is(BlockTags.LOGS);
    }
}
