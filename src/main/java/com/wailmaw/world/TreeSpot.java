package com.wailmaw.world;

import javax.annotation.Nullable;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.tags.BlockTags;
import net.minecraft.util.Mth;
import net.minecraft.world.level.Level;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.Vec3;

// half = half the trunk width. low: 0 can stand, 1 has to crouch, 2 only near the ground
public record TreeSpot(double x, double z, int y, double half, float low) {
    // has to match the peek animations
    public double ring() {
        return half + 0.55;
    }

    public Vec3 center() {
        return new Vec3(x, y, z);
    }

    public double angleTo(Vec3 p) {
        return Math.atan2(p.z - z, p.x - x);
    }

    @Nullable
    public Vec3 behind(Level level, Vec3 p) {
        return at(level, angleTo(p) + Math.PI);
    }

    public Vec3 head(Vec3 stand, Vec3 watched, boolean left) {
        double dx = watched.x - stand.x;
        double dz = watched.z - stand.z;
        double l = Math.max(0.01, Math.sqrt(dx * dx + dz * dz));
        dx /= l;
        dz /= l;
        double side = (left ? -1 : 1) * (half + 0.42);
        double ahead = low > 1 ? 1.25 : 0.85;
        return stand.add(dx * ahead - dz * side, headHeight(low), dz * ahead + dx * side);
    }

    public static double headHeight(double low) {
        return low <= 1 ? 3.45 - 1.05 * low : 2.4 - 1.25 * (low - 1);
    }

    // it leans up to two blocks out, so the leaves further from the trunk count as well
    public static int room(Level level, double x, double z, int y, int most) {
        BlockPos.MutableBlockPos p = new BlockPos.MutableBlockPos();
        for (int dy = 1; dy < most; dy++) {
            for (int i = 0; i < 25; i++) {
                if (
                    level
                        .getBlockState(p.set(Mth.floor(x) + (i % 5) - 2, y + dy, Mth.floor(z) + i / 5 - 2))
                        .is(BlockTags.LEAVES)
                ) {
                    return dy;
                }
            }
        }
        return most;
    }

    // measured from the stalking poses: head, hands and folded antlers stay below the leaves
    public static float crouch(int room) {
        return switch (room) {
            case 0, 1, 2 -> 2.0F;
            case 3 -> 1.65F;
            case 4 -> 1.0F;
            case 5 -> 0.25F;
            default -> 0.0F;
        };
    }

    @Nullable
    public Vec3 at(Level level, double angle) {
        double px = x + Math.cos(angle) * ring();
        double pz = z + Math.sin(angle) * ring();
        BlockPos.MutableBlockPos pos = new BlockPos.MutableBlockPos();
        for (int dy = 2; dy >= -2; dy--) {
            pos.set(Mth.floor(px), y + dy - 1, Mth.floor(pz));
            var state = level.getBlockState(pos);
            var shape = state.getCollisionShape(level, pos);
            if (!shape.isEmpty() && !state.is(BlockTags.LEAVES)) {
                double top = pos.getY() + shape.max(Direction.Axis.Y);
                Vec3 v = new Vec3(px, top, pz);
                return free(level, v) ? v : null;
            }
        }
        return null;
    }

    public static boolean free(Level level, Vec3 v) {
        AABB box = new AABB(v.x - 0.28, v.y + 0.05, v.z - 0.28, v.x + 0.28, v.y + 1.9, v.z + 0.28);
        for (BlockPos p : BlockPos.betweenClosed(
            Mth.floor(box.minX),
            Mth.floor(box.minY),
            Mth.floor(box.minZ),
            Mth.floor(box.maxX),
            Mth.floor(box.maxY),
            Mth.floor(box.maxZ)
        )) {
            var shape = level.getBlockState(p).getCollisionShape(level, p);
            if (!shape.isEmpty() && shape.bounds().move(p).intersects(box)) {
                return false;
            }
        }
        return true;
    }
}
