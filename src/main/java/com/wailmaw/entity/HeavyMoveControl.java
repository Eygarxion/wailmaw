package com.wailmaw.entity;

import net.minecraft.world.entity.ai.control.MoveControl;

class HeavyMoveControl extends MoveControl {

    private final WailmawEntity body;

    HeavyMoveControl(WailmawEntity mob) {
        super(mob);
        body = mob;
    }

    @Override
    protected float rotlerp(float a, float b, float max) {
        return super.rotlerp(a, b, Math.min(max, body.getState().hunting() ? 28 : 9));
    }
}
