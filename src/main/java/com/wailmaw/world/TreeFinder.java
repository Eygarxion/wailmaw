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
        Set<Long> seen = new HashSet<>();
        int wx = (int) Math.floor(watched.x);
        int wz = (int) Math.floor(watched.z);
        int r = (int) Math.ceil(max);
        int y = (int) Math.round(watched.y);
        for (int cx = (wx - r) >> 4; cx <= (wx + r) >> 4; cx++) {
            for (int cz = (wz - r) >> 4; cz <= (wz + r) >> 4; cz++) {
                LevelChunk chunk = level.getChunkSource().getChunkNow(cx, cz);
                if (chunk == null) {
                    continue;
                }
                for (int i = 0; i < 256; i++) {
                    int x = (cx << 4) + (i & 15),
                        z = (cz << 4) + (i >> 4);
                    double d = Math.sqrt(sq(x + 0.5 - watched.x) + sq(z + 0.5 - watched.z));
                    if (d < min || d > max) {
                        continue;
                    }
                    // this heightmap skips leaves, so a tree gives its top log
                    int top = chunk.getHeight(Heightmap.Types.MOTION_BLOCKING_NO_LEAVES, x & 15, z & 15);
                    if (Math.abs(top - y) < 48 && log(chunk.getBlockState(new BlockPos(x, top, z)))) {
                        TreeSpot spot = probe(level, x, z, top, y, seen);
                        if (spot != null && allowed.test(spot)) {
                            double h = Math.sqrt(sq(spot.x() - home.x) + sq(spot.z() - home.z));
                            found.add(
                                new Candidate(
                                    spot,
                                    random.nextDouble() * 8 -
                                        Math.abs(d - (min * 0.55 + max * 0.45)) * 0.35 -
                                        h * 0.12 -
                                        spot.low() * 4 +
                                        (spot.half() > 0.6 ? 5 : 0) -
                                        Math.abs(spot.y() - watched.y) * 0.5
                                )
                            );
                        }
                    }
                }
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

    private record Candidate(TreeSpot spot, double score) {}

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
        if (room < 2) {
            return null;
        }
        // it leans up to two blocks out, so the leaves further from the trunk count as well
        for (int dx = -2; dx <= 2; dx++) {
            for (int dz = -2; dz <= 2; dz++) {
                int bx = (int) Math.floor(cx + dx);
                int bz = (int) Math.floor(cz + dz);
                for (int dy = 1; dy < room; dy++) {
                    if (level.getBlockState(p.set(bx, base + dy, bz)).is(BlockTags.LEAVES)) {
                        room = dy;
                    }
                }
            }
        }
        if (room < 2) {
            return null;
        }
        return new TreeSpot(cx, cz, base, half, crouch(room));
    }

    // measured from the peek poses: head and folded antlers stay below the leaves
    private static float crouch(int room) {
        return switch (room) {
            case 2 -> 2.0F;
            case 3 -> 1.5F;
            case 4 -> 0.85F;
            case 5 -> 0.25F;
            default -> 0.0F;
        };
    }

    private static boolean log(BlockState s) {
        return s.is(BlockTags.LOGS);
    }
}
