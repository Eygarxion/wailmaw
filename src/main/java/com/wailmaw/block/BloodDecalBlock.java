package com.wailmaw.block;

import com.mojang.serialization.MapCodec;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.world.level.BlockGetter;
import net.minecraft.world.level.LevelAccessor;
import net.minecraft.world.level.block.MultifaceBlock;
import net.minecraft.world.level.block.MultifaceSpreader;
import net.minecraft.world.level.block.state.BlockBehaviour;
import net.minecraft.world.level.block.state.BlockState;

public class BloodDecalBlock extends MultifaceBlock {

    private static final MapCodec<BloodDecalBlock> CODEC = simpleCodec(BloodDecalBlock::new);
    private final MultifaceSpreader spreader = new MultifaceSpreader(this);

    public BloodDecalBlock(BlockBehaviour.Properties properties) {
        super(properties);
    }

    @Override
    protected MapCodec<? extends MultifaceBlock> codec() {
        return CODEC;
    }

    @Override
    public MultifaceSpreader getSpreader() {
        return spreader;
    }

    @Override
    protected boolean propagatesSkylightDown(BlockState state, BlockGetter level, BlockPos pos) {
        return true;
    }

    public static boolean roomFor(BlockState state) {
        return (
            state.isAir() ||
            (state.canBeReplaced() && state.getFluidState().isEmpty() && !(state.getBlock() instanceof BloodDecalBlock))
        );
    }

    public boolean put(LevelAccessor level, BlockPos pos, Direction face) {
        BlockState old = level.getBlockState(pos);
        if (!old.is(this) && !roomFor(old)) {
            return false;
        }
        BlockState state = getStateForPlacement(old, level, pos, face);
        return state != null && level.setBlock(pos, state, 3);
    }
}
