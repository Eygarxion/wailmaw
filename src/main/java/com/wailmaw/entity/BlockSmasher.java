package com.wailmaw.entity;

import com.wailmaw.WailmawConfig;
import com.wailmaw.registry.ModContent;
import java.util.ArrayList;
import java.util.List;
import javax.annotation.Nullable;
import net.minecraft.core.BlockPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.tags.BlockTags;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.level.block.DoorBlock;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.Vec3;
import net.minecraft.world.phys.shapes.VoxelShape;
import net.neoforged.neoforge.event.EventHooks;

class BlockSmasher {

    private final WailmawEntity mob;
    private int smashTimer = -1;

    @Nullable
    private BlockPos smashTarget;

    BlockSmasher(WailmawEntity mob) {
        this.mob = mob;
    }

    void cancel() {
        smashTimer = -1;
    }

    void smashAhead(ServerLevel level, LivingEntity target) {
        if (!mayTear(level)) {
            return;
        }
        breakThrough(level);
        if (smashTimer >= 0) {
            mob.setDeltaMovement(mob.getDeltaMovement().multiply(0.6, 1, 0.6));
            if (--smashTimer < 0 && smashTarget != null) {
                breakBlock(level, smashTarget, true);
                smashTarget = null;
            }
            return;
        }
        Vec3 dir = null;
        var path = mob.getNavigation().getPath();
        if (path != null && !path.isDone()) {
            dir = path.getNextEntityPos(mob).subtract(mob.position());
        }
        if (dir == null || dir.horizontalDistanceSqr() < 0.04) {
            dir = target.position().subtract(mob.position());
        }
        double l = dir.horizontalDistance();
        if (l < 0.01) {
            return;
        }
        dir = new Vec3(dir.x / l, 0, dir.z / l);
        boolean low = mob.getState().low;
        int broken = 0;
        AABB front = mob.slimBox(mob.position()).move(dir.scale(0.75)).inflate(0.08, 0, 0.08);
        if (
            mob.horizontalCollision ||
            (path != null && !path.isDone() && path.getNextNodePos().getY() > mob.getBlockY())
        ) {
            front = front.minmax(mob.slimBox(mob.position())).expandTowards(0, 1.05, 0); // needs the room above for the step
        }
        // the head and the antlers are far ahead of the feet
        AABB wide = front
            .setMinY(front.minY + 1.0)
            .setMaxY(front.minY + (low ? 4.2 : 4.9))
            .inflate(0.5, 0, 0.5)
            .expandTowards(dir.scale(low ? 1.6 : 0.9));
        AABB all = front.minmax(wide).move(0, 0.02, 0);
        for (BlockPos b : BlockPos.betweenClosed(
            BlockPos.containing(all.minX, all.minY, all.minZ),
            BlockPos.containing(all.maxX, all.maxY, all.maxZ)
        )) {
            BlockState st = level.getBlockState(b);
            if (st.isAir() || !mob.canSmash(st, b)) {
                continue;
            }
            boolean leaves = st.is(BlockTags.LEAVES);
            if (
                !new AABB(b).intersects(leaves ? all : front.move(0, 0.02, 0)) ||
                st.getCollisionShape(level, b).isEmpty()
            ) {
                continue;
            }
            if (st.getBlock() instanceof DoorBlock || st.is(BlockTags.TRAPDOORS) || st.is(BlockTags.FENCE_GATES)) {
                if (st.getBlock() instanceof DoorBlock && st.getValue(DoorBlock.OPEN) && !mob.horizontalCollision) {
                    continue;
                }
                smashTarget = b.immutable();
                smashTimer = WailmawEntity.HIT_TICK - 1;
                if (!low) {
                    mob.broadcast(WailmawEntity.EVENT_SMASH);
                } else {
                    mob.broadcast(WailmawEntity.EVENT_QUAD_BITE);
                }
                return;
            }
            breakBlock(level, b.immutable(), !leaves);
            if (++broken >= 12) {
                return;
            }
        }
    }

    boolean mayTear(ServerLevel level) {
        return WailmawConfig.BREAK_BLOCKS.get() && EventHooks.canEntityGrief(level, mob);
    }

    // treetops don't carry it
    void breakThrough(ServerLevel level) {
        if (!mob.onGround()) {
            return;
        }
        AABB feet = mob
            .slimBox(mob.position())
            .setMaxY(mob.getY() - 0.05)
            .setMinY(mob.getY() - 0.1);
        List<BlockPos> below = new ArrayList<>();
        for (BlockPos p : BlockPos.betweenClosed(
            BlockPos.containing(feet.minX, feet.minY, feet.minZ),
            BlockPos.containing(feet.maxX, feet.maxY, feet.maxZ)
        )) {
            BlockState state = level.getBlockState(p);
            if (state.is(BlockTags.LEAVES)) {
                below.add(p.immutable());
            } else if (!state.getCollisionShape(level, p).isEmpty()) {
                return;
            }
        }
        below.forEach(p -> breakBlock(level, p, false));
        if (!below.isEmpty()) {
            mob.playSound(ModContent.TEAR.get(), 1.4F, 0.85F);
        }
    }

    void tearBranches(ServerLevel level, Vec3 towards) {
        if (!mayTear(level)) {
            return;
        }
        Vec3 to = towards.subtract(mob.position());
        double l = Math.max(0.01, to.horizontalDistance());
        Vec3 middle = mob.position().add((to.x / l) * 0.9, 3.4, (to.z / l) * 0.9);
        for (BlockPos p : BlockPos.betweenClosed(
            BlockPos.containing(middle.x - 2.2, middle.y - 3.2, middle.z - 2.2),
            BlockPos.containing(middle.x + 2.2, middle.y + 2.4, middle.z + 2.2)
        )) {
            if (
                Mth.square(p.getX() + 0.5 - middle.x) + Mth.square(p.getZ() + 0.5 - middle.z) < 2.3 * 2.3 &&
                level.getBlockState(p).is(BlockTags.LEAVES)
            ) {
                breakBlock(level, p.immutable(), false);
            }
        }
    }

    void breakBlock(ServerLevel level, BlockPos pos, boolean loud) {
        BlockState st = level.getBlockState(pos);
        if (mob.canSmash(st, pos)) {
            level.destroyBlock(pos, WailmawConfig.DROP_BROKEN_BLOCKS.get(), mob);
            if (loud) {
                mob.playSound(ModContent.SMASH.get(), 2.0F, 0.95F + mob.getRandom().nextFloat() * 0.1F);
            }
        }
    }

    boolean needsToDuck(ServerLevel level) {
        return lowCeiling(level, 0) || (mob.horizontalCollision && lowCeiling(level, 1));
    }

    private boolean lowCeiling(ServerLevel level, int step) {
        Vec3 v = mob.getDeltaMovement();
        double l = v.horizontalDistance();
        Vec3 dir = l > 0.03 ? new Vec3(v.x / l, 0, v.z / l) : Vec3.directionFromRotation(0, mob.getYRot());
        for (double s = 0; s <= 1.8; s += 0.9) {
            Vec3 p = mob.position().add(dir.scale(s)).add(0, step, 0);
            AABB above = new AABB(p.x - 0.4, p.y + 1.95, p.z - 0.4, p.x + 0.4, p.y + 2.85, p.z + 0.4);
            for (BlockPos b : BlockPos.betweenClosed(
                BlockPos.containing(above.minX, above.minY, above.minZ),
                BlockPos.containing(above.maxX, above.maxY, above.maxZ)
            )) {
                BlockState st = level.getBlockState(b);
                VoxelShape shape = st.getCollisionShape(level, b);
                if (
                    !shape.isEmpty() &&
                    shape.bounds().move(b).intersects(above) &&
                    !(mob.maySmash() && mob.canSmash(st, b))
                ) {
                    return true;
                }
            }
        }
        return false;
    }
}
