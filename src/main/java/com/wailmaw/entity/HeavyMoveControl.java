package com.wailmaw.entity;

import net.minecraft.util.Mth;
import net.minecraft.world.entity.ai.control.MoveControl;

class HeavyMoveControl extends MoveControl {

    private final WailmawEntity body;

    HeavyMoveControl(WailmawEntity mob) {
        super(mob);
        body = mob;
    }

    @Override
    protected float rotlerp(float a, float b, float max) {
        WailmawState state = body.getState();
        return super.rotlerp(a, b, Math.min(max, state.hunting() ? 28 : state == WailmawState.SNEAK ? 20 : 9));
    }

    // vanilla waits for solid ground after a jump, in deep water that never comes
    @Override
    public void tick() {
        if (!body.swims()) {
            super.tick();
            return;
        }
        boolean moving = operation != Operation.WAIT;
        operation = Operation.WAIT;
        if (body.swimming().climbs()) {
            return;
        }
        double dx = wantedX - mob.getX();
        double dz = wantedZ - mob.getZ();
        if (!moving || dx * dx + dz * dz < 0.04) {
            mob.setZza(0);
            return;
        }
        float yaw = (float) (Mth.atan2(dz, dx) * Mth.RAD_TO_DEG) - 90;
        mob.setYRot(super.rotlerp(mob.getYRot(), yaw, body.getState().hunting() ? 13 : 4));
        float off = Mth.degreesDifference(mob.getYRot(), yaw) * Mth.DEG_TO_RAD;
        mob.setSpeed((float) body.swimming().speed() * Math.max(0.15F, Mth.cos(off)));
    }
}
