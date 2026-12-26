package com.wailmaw.entity;

import javax.annotation.Nullable;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.tags.FluidTags;
import net.minecraft.world.level.Level;
import net.minecraft.world.phys.Vec3;

// ground: what is under it, looked for up to 4 blocks down
public record Water(double surface, double ground) {
    @Nullable
    public static Water at(Level level, Vec3 at) {
        BlockPos.MutableBlockPos p = BlockPos.containing(at.x, at.y + 0.05, at.z).mutable();
        if (!wet(level, p) && !wet(level, p.move(Direction.DOWN))) {
            return null;
        }
        int top = p.getY();
        int bottom = top;
        while (wet(level, p.setY(top + 1))) {
            top++;
        }
        double surface = top + level.getFluidState(p.setY(top)).getHeight(level, p);
        while (at.y - bottom < 4 && wet(level, p.setY(bottom - 1))) {
            bottom--;
        }
        var shape = level.getBlockState(p.setY(bottom - 1)).getCollisionShape(level, p);
        return new Water(surface, shape.isEmpty() ? bottom : bottom - 1 + shape.max(Direction.Axis.Y));
    }

    public double depth() {
        return surface - ground;
    }

    // falling water doesn't carry anything
    private static boolean wet(Level level, BlockPos p) {
        var fluid = level.getFluidState(p);
        return (
            fluid.is(FluidTags.WATER) &&
            (fluid.isSource() || fluid.getAmount() < 8) &&
            level.getBlockState(p).getCollisionShape(level, p).isEmpty()
        );
    }
}
