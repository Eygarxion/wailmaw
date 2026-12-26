package com.wailmaw.entity;

import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.world.level.Level;
import net.minecraft.world.phys.Vec3;

// the edge of a bank it pulls itself up on
public record Ledge(BlockPos block, Direction side, double top) {
    static Ledge of(Level level, BlockPos block, Direction side) {
        var shape = level.getBlockState(block).getCollisionShape(level, block);
        return new Ledge(block, side, block.getY() + (shape.isEmpty() ? 1 : shape.max(Direction.Axis.Y)));
    }

    // how far it is to the wall, less than 0 past the edge
    public double away(Vec3 from) {
        Vec3 to = block.getCenter().subtract(from);
        return to.x * side.getStepX() + to.z * side.getStepZ() - 0.5;
    }

    // how far the middle of the block is to the left or right
    double aside(Vec3 from) {
        Vec3 to = block.getCenter().subtract(from);
        return side.getAxis() == Direction.Axis.X ? to.z : to.x;
    }
}
