package com.wailmaw.entity;

import javax.annotation.Nullable;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.world.entity.Mob;
import net.minecraft.world.entity.ai.navigation.GroundPathNavigation;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.PathNavigationRegion;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.pathfinder.Node;
import net.minecraft.world.level.pathfinder.PathFinder;
import net.minecraft.world.level.pathfinder.PathType;
import net.minecraft.world.level.pathfinder.PathfindingContext;
import net.minecraft.world.level.pathfinder.WalkNodeEvaluator;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.Vec3;

public final class WailmawNavigation extends GroundPathNavigation {

    public WailmawNavigation(WailmawEntity mob, Level level) {
        super(mob, level);
        setCanWalkOverFences(true);
    }

    @Override
    protected PathFinder createPathFinder(int maxVisitedNodes) {
        nodeEvaluator = new Evaluator();
        nodeEvaluator.setCanPassDoors(true);
        return new PathFinder(nodeEvaluator, maxVisitedNodes);
    }

    @Override
    protected void followThePath() {
        Vec3 me = getTempMobPos();
        // the vanilla check only works for 1 block wide mobs
        while (!path.isDone()) {
            Vec3 next = path.getNextEntityPos(mob);
            if (Math.abs(me.x - next.x) > 0.5 || Math.abs(me.z - next.z) > 0.5 || Math.abs(me.y - next.y) > 1.7) {
                break;
            }
            path.advance();
        }
        if (!path.isDone()) {
            super.followThePath();
        }
    }

    @Override
    public void tick() {
        super.tick();
        if (isDone() || !canUpdatePath()) {
            return;
        }
        int next = path.getNextNodeIndex();
        for (int i = Math.min(path.getNodeCount() - 1, next + 8); i > next; i--) {
            Vec3 to = path.getEntityPosAtNode(mob, i);
            if (straight(to)) {
                path.setNextNodeIndex(i);
                mob.getMoveControl().setWantedPosition(to.x, to.y, to.z, speedModifier);
                return;
            }
        }
    }

    public boolean straight(Vec3 to) {
        Vec3 d = to.subtract(mob.position());
        double l = d.horizontalDistance();
        if (Math.abs(d.y) > 0.6 || l > 24) {
            return false;
        }
        AABB box = mob
            .getDimensions(mob.getPose())
            .makeBoundingBox(mob.position())
            .deflate(0.02, 0, 0.02)
            .move(0, 0.65, 0)
            .contract(0, 0.7, 0);
        int steps = Math.max(1, (int) Math.ceil(l / 0.45));
        for (int i = 1; i <= steps; i++) {
            double t = (double) i / steps;
            BlockPos feet = BlockPos.containing(mob.getX() + d.x * t, mob.getY() + d.y * t + 0.3, mob.getZ() + d.z * t);
            if (
                !level.getFluidState(feet).isEmpty() ||
                (level.getBlockState(feet.below()).getCollisionShape(level, feet.below()).isEmpty() &&
                    level.getBlockState(feet).getCollisionShape(level, feet).isEmpty()) ||
                !level.noCollision(mob, box.move(d.x * t, d.y * t, d.z * t))
            ) {
                return false;
            }
        }
        return true;
    }

    private static final class Evaluator extends WalkNodeEvaluator {

        private boolean smashing;
        private WailmawEntity creature;

        @Override
        public void prepare(PathNavigationRegion level, Mob entity) {
            super.prepare(level, entity);
            creature = (WailmawEntity) entity;
            smashing = creature.maySmash();
            entityWidth = 1;
            entityDepth = 1;
            // it can go on all fours, 2 blocks are enough
            entityHeight = creature.getState().hunting() ? 2 : 3;
        }

        // vanilla won't step up with something overhead
        @Nullable
        @Override
        protected Node findAcceptedNode(
            int x,
            int y,
            int z,
            int climb,
            double floor,
            Direction direction,
            PathType from
        ) {
            Node node = super.findAcceptedNode(x, y, z, climb, floor, direction, from);
            if (node != null || climb <= 0 || !creature.getState().hunting()) {
                return node;
            }
            Node up = super.findAcceptedNode(x, y + 1, z, climb - 1, floor, direction, from);
            if (up == null || up.costMalus < 0 || up.y != y + 1) {
                return null;
            }
            BlockPos over = new BlockPos(x - direction.getStepX(), y + 2, z - direction.getStepZ());
            BlockState state = currentContext.getBlockState(over);
            return state.getCollisionShape(currentContext.level(), over).isEmpty() ||
                (smashing && creature.canSmash(state, over))
                ? up
                : null;
        }

        @Override
        public PathType getPathType(PathfindingContext context, int x, int y, int z) {
            PathType type = super.getPathType(context, x, y, z);
            if (type == PathType.LEAVES && !smashing) {
                return PathType.OPEN;
            }
            if (smashing && type != PathType.OPEN && type != PathType.WALKABLE) {
                BlockPos pos = new BlockPos(x, y, z);
                if (creature.canSmash(context.getBlockState(pos), pos)) {
                    BlockPos below = pos.below();
                    boolean floor =
                        !context.getBlockState(below).getCollisionShape(context.level(), below).isEmpty() &&
                        !creature.canSmash(context.getBlockState(below), below);
                    return floor ? PathType.WALKABLE_DOOR : PathType.OPEN;
                }
            }
            return type;
        }
    }
}
