package com.wailmaw.block;

import javax.annotation.Nullable;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.world.item.context.BlockPlaceContext;
import net.minecraft.world.level.BlockGetter;
import net.minecraft.world.level.LevelAccessor;
import net.minecraft.world.level.LevelReader;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.state.BlockBehaviour;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.StateDefinition;
import net.minecraft.world.level.block.state.properties.BooleanProperty;
import net.minecraft.world.phys.shapes.CollisionContext;
import net.minecraft.world.phys.shapes.VoxelShape;

public class SkullTrophyBlock extends GoreBlock {

    public static final BooleanProperty HANGING = BooleanProperty.create("hanging");

    private static final VoxelShape NORTH = Block.box(2, 1, 2, 14, 15, 16);
    private static final VoxelShape SOUTH = Block.box(2, 1, 0, 14, 15, 14);
    private static final VoxelShape WEST = Block.box(2, 1, 2, 16, 15, 14);
    private static final VoxelShape EAST = Block.box(0, 1, 2, 14, 15, 14);

    public SkullTrophyBlock(BlockBehaviour.Properties properties) {
        super(properties, 12);
        registerDefaultState(defaultBlockState().setValue(HANGING, false));
    }

    @Override
    protected void createBlockStateDefinition(StateDefinition.Builder<Block, BlockState> builder) {
        super.createBlockStateDefinition(builder);
        builder.add(HANGING);
    }

    @Override
    @Nullable
    public BlockState getStateForPlacement(BlockPlaceContext context) {
        Direction side = context.getClickedFace();
        if (side.getAxis().isHorizontal()) {
            BlockState wall = defaultBlockState().setValue(FACING, side).setValue(HANGING, true);
            if (wall.canSurvive(context.getLevel(), context.getClickedPos())) {
                return wall;
            }
        }
        return super.getStateForPlacement(context);
    }

    @Override
    protected boolean canSurvive(BlockState state, LevelReader level, BlockPos pos) {
        if (!state.getValue(HANGING)) {
            return super.canSurvive(state, level, pos);
        }
        Direction facing = state.getValue(FACING);
        BlockPos wall = pos.relative(facing.getOpposite());
        return level.getBlockState(wall).isFaceSturdy(level, wall, facing);
    }

    @Override
    protected BlockState updateShape(
        BlockState state,
        Direction direction,
        BlockState neighbour,
        LevelAccessor level,
        BlockPos pos,
        BlockPos neighbourPos
    ) {
        if (state.getValue(HANGING)) {
            boolean lost = direction == state.getValue(FACING).getOpposite() && !canSurvive(state, level, pos);
            return lost ? Blocks.AIR.defaultBlockState() : state;
        }
        return super.updateShape(state, direction, neighbour, level, pos, neighbourPos);
    }

    @Override
    protected VoxelShape getShape(BlockState state, BlockGetter level, BlockPos pos, CollisionContext context) {
        if (!state.getValue(HANGING)) {
            return super.getShape(state, level, pos, context);
        }
        return switch (state.getValue(FACING)) {
            case SOUTH -> SOUTH;
            case WEST -> WEST;
            case EAST -> EAST;
            default -> NORTH;
        };
    }
}
