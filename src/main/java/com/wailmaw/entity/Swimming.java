package com.wailmaw.entity;

import com.wailmaw.WailmawConfig;
import javax.annotation.Nullable;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.MoverType;
import net.minecraft.world.phys.Vec3;

// deep water, the body hangs below the surface and never touches the ground
class Swimming {

    // how far its feet are under water, the swim animations are made for this
    private static final double FLOAT = 1.25;
    // a bit slower than a player who swims for his life
    private static final double FAST = 0.23;
    private static final double SLOW = 0.075;
    private final WailmawEntity mob;
    private double dive = Double.MAX_VALUE;

    @Nullable
    private Water water;

    Swimming(WailmawEntity mob) {
        this.mob = mob;
    }

    boolean deepEnough() {
        water = mob.getState().stalking() ? null : Water.at(mob.level(), mob.position());
        if (water == null) {
            return false;
        }
        double under = water.surface() - mob.getY();
        return mob.swims() ? water.depth() > 1.3 && under > -0.1 : water.depth() > 1.6 && under > 0.3;
    }

    double speed() {
        return mob.getState().hunting() ? FAST * WailmawConfig.RUN_SPEED.get() : SLOW;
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
        if (water == null) {
            return;
        }
        boolean hunting = mob.getState().hunting();
        Vec3 v = mob.getDeltaMovement();
        float yaw = mob.getYRot() * Mth.DEG_TO_RAD;
        double grip = hunting ? 0.14 : 0.06;
        double top = water.surface() - FLOAT + 0.05 * Mth.sin(mob.tickCount * 0.11F);
        double y = Math.clamp(dive, Math.min(top, water.ground() + 0.7), top);
        double up = Mth.lerp(0.25, v.y, Math.clamp((y - mob.getY()) * 0.2, -0.22, 0.16));
        if (mob.horizontalCollision && mob.zza > 0) {
            // enough of a jump for the bank and no more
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
