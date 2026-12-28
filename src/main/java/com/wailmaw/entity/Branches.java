package com.wailmaw.entity;

import com.wailmaw.registry.ModContent;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import net.minecraft.core.BlockPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.tags.BlockTags;
import net.minecraft.util.Mth;
import net.minecraft.world.level.BlockGetter;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.phys.Vec3;

// Roaming under trees: it ducks or crawls where the leaves leave some room and tears out the rest
class Branches {

    // blocks of room it needs to walk upright
    static final int TALL = 6;
    private static final int TEAR_TICKS = 17;
    private final WailmawEntity mob;
    private final BlockSmasher smasher;
    private final List<BlockPos> leaves = new ArrayList<>();
    private int room;
    private int crowd;
    private boolean roof;
    private int tearTimer = -1;
    private int stayLow;
    // it won't bother to tear more leaves than this if it can duck
    private int patience;
    private Vec3 dir = Vec3.ZERO;

    Branches(WailmawEntity mob, BlockSmasher smasher) {
        this.mob = mob;
        this.smasher = smasher;
    }

    // free blocks from the feet up
    static int room(BlockGetter level, int x, int y, int z) {
        BlockPos.MutableBlockPos p = new BlockPos.MutableBlockPos(x, y, z);
        int h = 0;
        while (
            h < TALL &&
            level
                .getBlockState(p.setY(y + h))
                .getCollisionShape(level, p)
                .isEmpty()
        ) {
            h++;
        }
        return h;
    }

    void letGo() {
        tearTimer = -1;
    }

    void stayLow(int ticks) {
        stayLow = ticks;
    }

    // true while it is busy with a branch
    boolean tick(ServerLevel level) {
        if (tearTimer >= 0) {
            if (--tearTimer == TEAR_TICKS - WailmawEntity.HIT_TICK) {
                tear(level);
            }
            if (tearTimer < 5) {
                return false; // already walks on
            }
            float yaw = (float) (Mth.atan2(dir.z, dir.x) * Mth.RAD_TO_DEG) - 90;
            mob.setYRot(Mth.approachDegrees(mob.getYRot(), yaw, 9));
            return true;
        }
        dir = heading();
        boolean strong = smasher.mayTear(level);
        if (strong) {
            smasher.breakThrough(level);
            brush(level);
        }
        look(level);
        if (room == TALL) {
            patience = 3 + mob.getRandom().nextInt(7);
        } else if (
            strong && !leaves.isEmpty() && !mob.getNavigation().isDone() && (room < 2 || (!roof && crowd <= patience))
        ) {
            grab();
            return true;
        }
        duck();
        return false;
    }

    // no time to stop for a branch
    void hurry(ServerLevel level) {
        letGo();
        dir = heading();
        if (smasher.mayTear(level)) {
            smasher.breakThrough(level);
            brush(level);
        }
        look(level);
        duck();
    }

    private void duck() {
        float low = room >= TALL ? 0 : room == 5 ? 0.5F : room == 4 ? 1 : room == 3 ? 1.4F : 2;
        if (low >= mob.crouch()) {
            stayLow = 25;
            mob.setLow(low);
        } else if (--stayLow < 0) {
            mob.setLow(low);
        }
    }

    // what touches the body gives way
    void brush(ServerLevel level) {
        boolean leaps = mob.getState() == WailmawState.POUNCE;
        float low = !leaps && mob.getState().low ? 1 : mob.crouch();
        double back = mob.swims() ? -3.4 : leaps || low > 1.5 ? -2.4 : low >= 1 ? -1.4 : -0.6;
        double front = leaps ? 3.4 : low >= 1 ? 2.8 : 2;
        double side = low > 1.5 ? 1.6 : leaps ? 1.2 : 0.9;
        double top = mob.swims() ? 2.6 : low > 1.5 ? 1.6 : low >= 1 ? 2.9 : 5 - low;
        Vec3 ahead = Vec3.directionFromRotation(0, mob.yBodyRot);
        int broken = 0;
        for (double a = back; a <= front; a += 0.45) {
            boolean head = a > 0.8 && low < 1 && !mob.swims() && !leaps;
            double w = head ? 0.5 : side;
            for (double s = -w; s <= w; s += w / 2) {
                for (double h = head ? 3.3 : 0.2; h < top; h += 0.7) {
                    BlockPos p = BlockPos.containing(
                        mob.getX() + ahead.x * a - ahead.z * s,
                        mob.getY() + h,
                        mob.getZ() + ahead.z * a + ahead.x * s
                    );
                    if (level.getBlockState(p).is(BlockTags.LEAVES)) {
                        smasher.breakBlock(level, p, false);
                        if (++broken >= (mob.getState() == WailmawState.ROAM ? 3 : 10)) {
                            return;
                        }
                    }
                }
            }
        }
    }

    private Vec3 heading() {
        var path = mob.getNavigation().getPath();
        if (path != null && !path.isDone()) {
            Vec3 to = path.getNextEntityPos(mob).subtract(mob.position());
            double l = to.horizontalDistance();
            if (l > 0.3) {
                return new Vec3(to.x / l, 0, to.z / l);
            }
        }
        return Vec3.directionFromRotation(0, mob.yBodyRot);
    }

    private void look(ServerLevel level) {
        leaves.clear();
        room = TALL;
        crowd = 0;
        roof = false;
        int y = Mth.floor(mob.getY() + 0.3);
        var path = mob.getNavigation().getPath();
        // it needs the room before it can take the step
        int here = path != null && !path.isDone() && path.getNextNodePos().getY() > y ? y + 1 : y;
        Set<Long> seen = new HashSet<>();
        // what only touches a shoulder is no reason to stop, see brush
        double wide = mob.crouch() > 1.5 ? 1 : 0.6;
        for (double ahead = -0.9; ahead < 7; ahead += 0.65) {
            for (double side = -wide; side <= wide; side += wide / 2) {
                int x = Mth.floor(mob.getX() + dir.x * ahead - dir.z * side);
                int z = Mth.floor(mob.getZ() + dir.z * ahead + dir.x * side);
                if (seen.add(BlockPos.asLong(x, 0, z))) {
                    column(level, x, ahead < 0.9 ? here : y, z, ahead < 3.2);
                }
            }
        }
    }

    private void column(ServerLevel level, int x, int y, int z, boolean near) {
        BlockPos.MutableBlockPos p = new BlockPos.MutableBlockPos(x, y, z);
        if (solid(level, p)) {
            y++; // a step, unless it goes on
            if (solid(level, p.setY(y))) {
                return;
            }
        }
        for (int h = 0; h < TALL; h++) {
            p.setY(y + h);
            boolean leaf = level.getBlockState(p).is(BlockTags.LEAVES);
            if (leaf) {
                crowd++;
            }
            if (near && leaf) {
                leaves.add(p.immutable());
                room = Math.min(room, h);
            } else if (!leaf && solid(level, p)) {
                if (near) {
                    room = Math.min(room, h);
                    roof = true;
                }
                return;
            }
        }
    }

    private static boolean solid(ServerLevel level, BlockPos p) {
        BlockState state = level.getBlockState(p);
        return !state.is(BlockTags.LEAVES) && !state.getCollisionShape(level, p).isEmpty();
    }

    private void grab() {
        mob.getNavigation().stop();
        tearTimer = TEAR_TICKS;
        mob.broadcast(
            mob.crouch() >= 1
                ? WailmawEntity.EVENT_SNAP
                : mob.getRandom().nextBoolean()
                  ? WailmawEntity.EVENT_CLAW_RIGHT
                  : WailmawEntity.EVENT_CLAW_LEFT
        );
    }

    private void tear(ServerLevel level) {
        look(level);
        boolean down = mob.crouch() >= 1;
        Vec3 hand = mob
            .position()
            .add(dir.scale(down ? 1.8 : 1.3))
            .add(0, down ? 1 : 3.4, 0);
        // first what blocks the way, then what is closest
        leaves.sort(Comparator.comparingDouble(p -> p.getCenter().distanceToSqr(hand) + (low(p) ? 0 : 20)));
        int n = Math.min(leaves.size(), 10);
        for (BlockPos p : leaves.subList(0, n)) {
            smasher.breakBlock(level, p, false);
        }
        if (n > 0) {
            mob.playSound(ModContent.TEAR.get(), 1.6F, 0.92F + mob.getRandom().nextFloat() * 0.16F);
        }
    }

    private boolean low(BlockPos p) {
        return room < 2 && p.getY() < mob.getY() + 2.3;
    }
}
