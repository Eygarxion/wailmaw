package com.wailmaw.entity;

import com.wailmaw.world.TreeFinder;
import net.minecraft.core.BlockPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.phys.Vec3;

final class Sight {

    private Sight() {}

    static boolean facing(Player p, Vec3 point, double cos) {
        return p.getViewVector(1).dot(point.subtract(p.getEyePosition()).normalize()) > cos;
    }

    static boolean sees(ServerLevel level, Player p, Vec3 point, double cos) {
        return (
            facing(p, point, cos) &&
            p.getEyePosition().distanceToSqr(point) < 64 * 64 &&
            TreeFinder.clear(level, p.getEyePosition(), point)
        );
    }

    static boolean anyoneSees(ServerLevel level, WailmawEntity mob) {
        for (Player p : level.players()) {
            if (
                !p.isSpectator() &&
                (sees(level, p, mob.headPosition(), 0.45) || sees(level, p, mob.position().add(0, 1.2, 0), 0.45))
            ) {
                return true;
            }
        }
        return false;
    }

    static boolean outdoors(ServerLevel level, Player p) {
        return level.canSeeSky(BlockPos.containing(p.getX(), p.getEyeY(), p.getZ()).above());
    }
}
