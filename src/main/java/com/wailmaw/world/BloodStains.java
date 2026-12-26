package com.wailmaw.world;

import com.wailmaw.WailmawConfig;
import com.wailmaw.block.BloodDecalBlock;
import com.wailmaw.registry.ModContent;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.tags.BlockTags;
import net.minecraft.util.Mth;
import net.minecraft.util.RandomSource;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.HorizontalDirectionalBlock;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.phys.Vec3;

public final class BloodStains {

    private BloodStains() {}

    private static boolean onFloor(ServerLevel level, BlockPos around, BloodDecalBlock block) {
        for (int dy = 1; dy >= -2; dy--) {
            BlockPos p = around.above(dy);
            if (
                BloodDecalBlock.roomFor(level.getBlockState(p)) &&
                !BloodDecalBlock.roomFor(level.getBlockState(p.below()))
            ) {
                return block.put(level, p, Direction.DOWN);
            }
        }
        return false;
    }

    public static void splatter(ServerLevel level, BlockPos center, int count, int radius, RandomSource random) {
        if (!WailmawConfig.LEAVE_BLOOD.get()) {
            return;
        }
        for (int i = 0; i < count; i++) {
            onFloor(
                level,
                center.offset(random.nextInt(radius * 2 + 1) - radius, 0, random.nextInt(radius * 2 + 1) - radius),
                random.nextInt(4) == 0 ? ModContent.BLOOD_POOL.get() : ModContent.BLOOD_STAIN.get()
            );
        }
    }

    public static void kill(ServerLevel level, BlockPos pos, Vec3 away, RandomSource random) {
        if (!WailmawConfig.LEAVE_BLOOD.get()) {
            return;
        }
        for (BlockPos p : BlockPos.betweenClosed(pos.offset(-1, 0, -1), pos.offset(1, 1, 1))) {
            BlockState s = level.getBlockState(p);
            if (!s.isAir() && BloodDecalBlock.roomFor(s) && !s.is(BlockTags.SNOW)) {
                level.setBlock(p, Blocks.AIR.defaultBlockState(), 3);
            }
        }
        onFloor(level, pos, ModContent.BLOOD_POOL.get());
        splatter(level, pos, 7, 2, random);
        for (Direction d : Direction.Plane.HORIZONTAL) {
            BlockPos p = pos.relative(d).above(random.nextInt(2));
            if (random.nextInt(3) > 0) {
                (random.nextInt(3) == 0 ? ModContent.BLOODY_HANDPRINT : ModContent.BLOOD_STAIN).get().put(level, p, d);
            }
        }
        BlockPos scrap = pos.offset(random.nextInt(3) - 1, 0, random.nextInt(3) - 1);
        if (!scrap.equals(pos) && BloodDecalBlock.roomFor(level.getBlockState(scrap))) {
            BlockState gore = ModContent.GORE_PILE.get()
                .defaultBlockState()
                .setValue(HorizontalDirectionalBlock.FACING, Direction.Plane.HORIZONTAL.getRandomDirection(random));
            if (gore.canSurvive(level, scrap)) {
                level.setBlock(scrap, gore, 3);
            }
        }
        Vec3 dir = new Vec3(away.x - pos.getX(), 0, away.z - pos.getZ());
        double l = dir.length();
        if (l > 2) {
            dir = dir.scale(1 / l);
            for (int i = 1; i <= Math.min(9, l); i++) {
                if (random.nextInt(4) > 0) {
                    onFloor(
                        level,
                        BlockPos.containing(
                            pos.getX() + 0.5 + dir.x * (i + 1),
                            pos.getY(),
                            pos.getZ() + 0.5 + dir.z * (i + 1)
                        ),
                        i % 3 == 0 ? ModContent.BLOOD_STAIN.get() : ModContent.BLOOD_SMEAR.get()
                    );
                }
            }
        }
    }

    public static void traces(ServerLevel level, TreeSpot spot, Vec3 stood, RandomSource random) {
        Direction side = Direction.getNearest(stood.x - spot.x(), 0, stood.z - spot.z());
        BlockPos trunk = BlockPos.containing(
            spot.x() + side.getStepX() * (spot.half() - 0.5) - (spot.half() > 0.6 ? 0.1 : 0),
            spot.y(),
            spot.z() + side.getStepZ() * (spot.half() - 0.5) - (spot.half() > 0.6 ? 0.1 : 0)
        );
        for (int y = 1; y <= 2; y++) {
            BlockPos p = trunk.above(y);
            if (level.getBlockState(p).is(BlockTags.LOGS) && random.nextInt(4) > 0) {
                ModContent.CLAW_MARKS.get().put(level, p.relative(side), side.getOpposite());
            }
        }
        if (random.nextBoolean()) {
            splatter(level, BlockPos.containing(stood.x, stood.y, stood.z), 1 + random.nextInt(2), 1, random);
        }
        if (random.nextInt(4) == 0) {
            BlockPos p = BlockPos.containing(stood.x, stood.y + 0.1, stood.z).relative(side);
            BlockState bones = ModContent.BONE_PILE.get()
                .defaultBlockState()
                .setValue(
                    HorizontalDirectionalBlock.FACING,
                    Direction.from2DDataValue(Mth.floor(random.nextFloat() * 4))
                );
            if (BloodDecalBlock.roomFor(level.getBlockState(p)) && bones.canSurvive(level, p)) {
                level.setBlock(p, bones, 3);
            }
        }
    }
}
