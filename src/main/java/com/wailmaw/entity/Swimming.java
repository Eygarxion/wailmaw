package com.wailmaw.entity;

import com.wailmaw.WailmawConfig;
import javax.annotation.Nullable;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.tags.FluidTags;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.MoverType;
import net.minecraft.world.level.pathfinder.Path;
import net.minecraft.world.phys.Vec3;

// deep water, the body hangs below the surface and never touches the ground
class Swimming {

    // how far its feet are under water, the swim animations are made for this
    private static final double FLOAT = 1.25;
    // a bit slower than a player who swims for his life
    private static final double FAST = 0.23;
    private static final double SLOW = 0.075;
    // half as wide as its box, that close it can get to a wall
    private static final double CHEST = 0.46;
    private final WailmawEntity mob;
    private double dive = Double.MAX_VALUE;

    @Nullable
    private Water water;

    @Nullable
    private Ledge ledge;

    private int climbTicks;

    Swimming(WailmawEntity mob) {
        this.mob = mob;
    }

    boolean deepEnough() {
        if (ledge != null) {
            WailmawState state = mob.getState();
            if (mob.isAlive() && (state.walking() || state.hunting())) {
                return true;
            }
            letGo();
        }
        water = mob.getState().stalking() ? null : Water.at(mob.level(), mob.position());
        if (water == null) {
            return false;
        }
        double under = water.surface() - mob.getY();
        return mob.swims() ? water.depth() > 1.3 && under > -0.1 : water.depth() > 1.6 && under > 0.3;
    }

    boolean climbs() {
        return ledge != null;
    }

    double speed() {
        WailmawState state = mob.getState();
        return state.hunting() ? FAST * WailmawConfig.RUN_SPEED.get() : state == WailmawState.SNEAK ? 2 * SLOW : SLOW;
    }

    void surface() {
        dive = Double.MAX_VALUE;
    }

    // true if it can go straight for the target
    boolean follow(LivingEntity target, boolean sees) {
        boolean below = sees && water != null && target.getEyeY() < water.surface() - 0.6;
        dive = below ? target.getY(0.5) - 1.5 : Double.MAX_VALUE;
        if (!sees || !target.getRootVehicle().isInWater()) {
            return false;
        }
        double dx = target.getX() - mob.getX();
        double dz = target.getZ() - mob.getZ();
        if (dx * dx + dz * dz > 2.2 * 2.2) {
            mob.getMoveControl().setWantedPosition(target.getX(), target.getY(), target.getZ(), 1);
        }
        return true;
    }

    // instead of the vanilla physics, zza is the speed in blocks per tick here
    void travel() {
        boolean hunting = mob.getState().hunting();
        if (ledge != null) {
            climb(ledge, hunting);
            return;
        }
        if (water == null) {
            return;
        }
        ledge = landing();
        if (ledge != null) {
            mob.setLedge(ledge);
            climbTicks = 0;
        }
        Vec3 v = mob.getDeltaMovement();
        float yaw = mob.getYRot() * Mth.DEG_TO_RAD;
        double grip = hunting ? 0.14 : 0.06;
        double up = buoyancy(water);
        if (mob.horizontalCollision && mob.zza > 0) {
            // enough of a jump for a shelf under water and no more
            double rise = Math.max(0, bank(-Mth.sin(yaw), Mth.cos(yaw)) - mob.getY());
            up = Math.min(hunting ? 0.5 : 0.26, Math.sqrt(0.16 * (rise + 0.35)));
        }
        mob.setDeltaMovement(
            Mth.lerp(grip, v.x, -Mth.sin(yaw) * mob.zza),
            up,
            Mth.lerp(grip, v.z, Mth.cos(yaw) * mob.zza)
        );
        mob.move(MoverType.SELF, mob.getDeltaMovement());
    }

    private double buoyancy(Water water) {
        double top = water.surface() - FLOAT + 0.05 * Mth.sin(mob.tickCount * 0.11F);
        double y = Math.clamp(dive, Math.min(top, water.ground() + 0.7), top);
        return Mth.lerp(0.25, mob.getDeltaMovement().y, Math.clamp((y - mob.getY()) * 0.2, -0.22, 0.16));
    }

    // the bank its path leads to, once it can reach for it
    @Nullable
    private Ledge landing() {
        Path path = mob.getNavigation().getPath();
        if (path == null || path.isDone() || mob.zza <= 0 || water == null) {
            return null;
        }
        int next = path.getNextNodeIndex();
        for (int i = Math.max(1, next); i < Math.min(path.getNodeCount(), next + 2); i++) {
            BlockPos block = path.getNodePos(i).below();
            Direction side = side(block, path.getNodePos(i - 1));
            Ledge l = side == null ? null : Ledge.of(mob.level(), block, side);
            if (l != null && l.top() > water.surface() - 0.3) {
                return l;
            }
        }
        return null;
    }

    // which way to face to get from the water onto this block. At a corner it takes the side that is closer
    @Nullable
    private Direction side(BlockPos block, BlockPos before) {
        Direction best = null;
        double nearest = 1.3;
        for (Direction side : Direction.Plane.HORIZONTAL) {
            BlockPos front = block.relative(side.getOpposite()).atY(before.getY());
            double d = front.getCenter().subtract(mob.position()).horizontalDistance();
            if (
                d < nearest && front.distManhattan(before) < 2 && mob.level().getFluidState(front).is(FluidTags.WATER)
            ) {
                best = side;
                nearest = d;
            }
        }
        return best;
    }

    // the hands stay on the edge while the body goes up the wall and then over it, see the climb animation
    private void climb(Ledge to, boolean hunting) {
        double away = to.away(mob.position());
        double aside = to.aside(mob.position());
        double rise = to.top() - mob.getY();
        double speed = hunting ? 0.2 : 0.07;
        double ahead;
        double up;
        if (rise < 0.001) {
            ahead = speed * 0.85;
            up = -0.1;
        } else if (away > CHEST + 0.04 || Math.abs(aside) > 0.3) {
            ahead = Math.clamp(away - CHEST + 0.02, 0, speed);
            up = water == null ? 0 : buoyancy(water);
        } else {
            ahead = 0.05;
            up = Math.min(rise, (0.5 + 0.35 * rise) * (hunting ? 0.25 : 0.11));
        }
        Direction side = to.side();
        double slide = Math.clamp(aside, -speed, speed);
        mob.setDeltaMovement(
            side.getStepX() == 0 ? slide : side.getStepX() * ahead,
            up,
            side.getStepZ() == 0 ? slide : side.getStepZ() * ahead
        );
        mob.move(MoverType.SELF, mob.getDeltaMovement());
        mob.setYRot(Mth.approachDegrees(mob.getYRot(), side.toYRot(), hunting ? 14 : 6));
        if (away < -CHEST) {
            letGo();
            mob.leaveWater();
        } else if (++climbTicks > (hunting ? 50 : 130)) {
            letGo();
        }
    }

    private void letGo() {
        ledge = null;
        mob.setLedge(null);
    }

    // where the ground begins in front of it
    private double bank(double dx, double dz) {
        BlockPos.MutableBlockPos p = BlockPos.containing(
            mob.getX() + dx * 0.95,
            mob.getY() + 0.1,
            mob.getZ() + dz * 0.95
        ).mutable();
        double top = mob.getY();
        for (int i = 0; i < 4; i++) {
            var shape = mob.level().getBlockState(p).getCollisionShape(mob.level(), p);
            if (!shape.isEmpty()) {
                top = p.getY() + shape.max(Direction.Axis.Y);
            } else if (p.getY() > mob.getY() + 1) {
                break;
            }
            p.move(Direction.UP);
        }
        return top;
    }
}
