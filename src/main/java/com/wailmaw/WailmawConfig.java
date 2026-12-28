package com.wailmaw;

import net.neoforged.neoforge.common.ModConfigSpec;

// config/wailmaw-common.toml
public final class WailmawConfig {

    public static final ModConfigSpec SPEC;
    public static final ModConfigSpec.DoubleValue NIGHT_CHANCE;
    public static final ModConfigSpec.IntValue SEARCH_RADIUS;
    public static final ModConfigSpec.IntValue NOTICE_DISTANCE;
    public static final ModConfigSpec.DoubleValue TRIGGER_DISTANCE;
    public static final ModConfigSpec.DoubleValue PET_KILL_CHANCE;
    public static final ModConfigSpec.IntValue PET_RADIUS;
    public static final ModConfigSpec.IntValue CRY_MIN;
    public static final ModConfigSpec.IntValue CRY_MAX;
    public static final ModConfigSpec.DoubleValue CRY_VOLUME;
    public static final ModConfigSpec.DoubleValue RUN_SPEED;
    public static final ModConfigSpec.DoubleValue QUAD_SPEED;
    public static final ModConfigSpec.DoubleValue ATTACK_DAMAGE;
    public static final ModConfigSpec.BooleanValue BREAK_BLOCKS;
    public static final ModConfigSpec.BooleanValue DROP_BROKEN_BLOCKS;
    public static final ModConfigSpec.BooleanValue LEAVE_BLOOD;
    public static final ModConfigSpec.DoubleValue HIT_BLOOD_CHANCE;
    public static final ModConfigSpec.BooleanValue CHASE_CREATIVE;
    public static final ModConfigSpec.BooleanValue CAMERA_SHAKE;

    static {
        ModConfigSpec.Builder b = new ModConfigSpec.Builder();
        b.comment("Wailmaw settings").push("spawning");
        NIGHT_CHANCE = b.comment("Chance that it comes on a given night.").defineInRange("nightChance", 0.3, 0.0, 1.0);
        SEARCH_RADIUS = b
            .comment("How far from the player it looks for a tree to hide behind.")
            .defineInRange("treeSearchRadius", 40, 16, 64);
        b.pop().push("stalking");
        NOTICE_DISTANCE = b
            .comment("How far away it notices a player and hides behind a tree.")
            .defineInRange("noticeDistance", 48, 8, 64);
        TRIGGER_DISTANCE = b
            .comment("It attacks when the player comes this close to its tree.")
            .defineInRange("triggerDistance", 6.5, 2.0, 24.0);
        CRY_MIN = b.comment("Shortest pause between cries for help.").defineInRange("crySecondsMin", 14, 3, 600);
        CRY_MAX = b.comment("Longest pause between cries for help.").defineInRange("crySecondsMax", 34, 3, 900);
        CRY_VOLUME = b.comment("Loudness of the cries; 4 reaches 64 blocks.").defineInRange("cryVolume", 4.0, 0.5, 8.0);
        CHASE_CREATIVE = b
            .comment("Also reacts to creative players (without hurting them).")
            .define("chaseCreativePlayers", true);
        b.pop().push("chase");
        RUN_SPEED = b.comment("Upright speed; 1 = a sprinting player.").defineInRange("runSpeed", 1.0, 0.3, 2.0);
        QUAD_SPEED = b.comment("Speed on all fours.").defineInRange("fourLeggedSpeed", 1.1, 0.3, 2.5);
        ATTACK_DAMAGE = b.comment("Damage per hit (2 = one heart).").defineInRange("attackDamage", 9.0, 0.0, 200.0);
        BREAK_BLOCKS = b
            .comment("Tears leaves out of its way, and breaks the rest of #wailmaw:smashable while chasing.")
            .define("breakBlocks", true);
        DROP_BROKEN_BLOCKS = b.comment("Whether broken blocks drop as items.").define("dropBrokenBlocks", true);
        b.pop().push("pets");
        PET_KILL_CHANCE = b
            .comment("Chance that a pet dies if you sleep while it is around.")
            .defineInRange("petKillChance", 0.5, 0.0, 1.0);
        PET_RADIUS = b
            .comment("Pets within this distance of the bed are in danger.")
            .defineInRange("petSearchRadius", 64, 8, 128);
        b.pop().push("effects");
        LEAVE_BLOOD = b.comment("Leaves blood stains behind.").define("leaveBloodStains", true);
        HIT_BLOOD_CHANCE = b
            .comment("Chance that a hit on a player or animal leaves a stain on the ground.")
            .defineInRange("hitBloodChance", 0.18, 0.0, 1.0);
        CAMERA_SHAKE = b.comment("Heavy steps and the scream shake the camera.").define("cameraShake", true);
        b.pop();
        SPEC = b.build();
    }

    private WailmawConfig() {}
}
