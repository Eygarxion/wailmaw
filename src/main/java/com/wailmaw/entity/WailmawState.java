package com.wailmaw.entity;

public enum WailmawState {
    ROAM(false),
    PEEK(false),
    HIDE(false),
    SCREAM(false),
    CHASE(false),
    STUMBLE(true),
    QUAD(true),
    RISE(true),
    POUNCE(true),
    FEED(true),
    DAWN(false),
    // it has noticed somebody and gets behind a tree
    SNEAK(false);

    private static final WailmawState[] VALUES = values();
    public final boolean low;

    WailmawState(boolean low) {
        this.low = low;
    }

    public static WailmawState byId(int id) {
        return id >= 0 && id < VALUES.length ? VALUES[id] : ROAM;
    }

    // on its way through the forest, it ducks under branches
    public boolean walking() {
        return this == ROAM || this == SNEAK;
    }

    public boolean stalking() {
        return this == PEEK || this == HIDE;
    }

    public boolean hunting() {
        return this == CHASE || this == STUMBLE || this == QUAD || this == RISE || this == POUNCE;
    }
}
