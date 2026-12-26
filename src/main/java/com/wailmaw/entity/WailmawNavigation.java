package com.wailmaw.entity;

import javax.annotation.Nullable;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.tags.BlockTags;
import net.minecraft.tags.FluidTags;
import net.minecraft.util.Mth;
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
        WailmawEntity me = (WailmawEntity) mob;
        for (int i = Math.min(path.getNodeCount() - 1, next + 8); i > next; i--) {
            Vec3 to = path.getEntityPosAtNode(mob, i);
            if (me.swims() ? openWater(to) : straight(to) && (me.maySmash() || clear(to, next, i))) {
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

    private boolean openWater(Vec3 to) {
        Vec3 d = to.subtract(mob.position()).multiply(1, 0, 1);
        AABB box = mob.getDimensions(mob.getPose()).makeBoundingBox(mob.position()).deflate(0.05);
        int steps = Mth.ceil(d.length() / 0.5);
        for (int i = 1; i <= steps; i++) {
            Vec3 at = mob.position().add(d.scale((double) i / steps));
            BlockPos p = BlockPos.containing(at.x, at.y + 0.5, at.z);
            if (level.getFluidState(p).isEmpty() || !level.noCollision(mob, box.move(at.subtract(mob.position())))) {
                return false;
            }
        }
        return true;
    }

    // a shortcut must not lead under lower branches than the path does
    private boolean clear(Vec3 to, int from, int until) {
        int room = Branches.TALL;
        for (int i = from; i <= until; i++) {
            var n = path.getNode(i);
            room = Math.min(room, Branches.room(level, n.x, n.y, n.z));
        }
        Vec3 d = to.subtract(mob.position());
        int steps = Mth.ceil(d.horizontalDistance() / 0.5);
        for (int i = 1; i <= steps; i++) {
            BlockPos p = BlockPos.containing(
                mob
                    .position()
                    .add(d.scale((double) i / steps))
                    .add(0, 0.3, 0)
            );
            if (Branches.room(level, p.getX(), p.getY(), p.getZ()) < room) {
                return false;
            }
        }
        return true;
    }

    private static final class Evaluator extends WalkNodeEvaluator {

        private boolean smashing;
        private boolean tearing;
        private WailmawEntity creature;

        @Override
        public void prepare(PathNavigationRegion level, Mob entity) {
            super.prepare(level, entity);
            creature = (WailmawEntity) entity;
            smashing = creature.maySmash();
            tearing = creature.mayTear();
            entityWidth = 1;
            entityDepth = 1;
            // it can go on all fours, 2 blocks are enough
            entityHeight = 2;
        }

        // roaming: an open way is best, crawling is slower, tearing takes long and houses are left alone
        private float effort(Node n) {
            int room = Branches.room(currentContext.level(), n.x, n.y, n.z);
            if (room == 2 && !currentContext.getBlockState(new BlockPos(n.x, n.y + 2, n.z)).is(BlockTags.LEAVES)) {
                return -1;
            }
            float effort = room >= Branches.TALL ? 0 : room > 3 ? 0.8F : room >= 2 ? 2 : 8;
            for (Direction d : Direction.Plane.HORIZONTAL) {
                int side = Branches.room(currentContext.level(), n.x + d.getStepX(), n.y + 1, n.z + d.getStepZ());
                if (side < Branches.TALL - 1) {
                    effort += 0.25F;
                }
            }
            return effort;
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
            boolean hunting = creature.getState().hunting();
            if (node == null && climb > 0 && (hunting || tearing)) {
                node = stepUp(x, y, z, climb, floor, direction, from);
            }
            if (node == null && climb > 0 && from == PathType.WATER) {
                node = bank(x, y, z, floor, direction, from);
            }
            if (!hunting && node != null && node.costMalus >= 0) {
                float effort = effort(node);
                node.costMalus = effort < 0 ? effort : Math.max(node.costMalus, effort);
            }
            return node;
        }

        @Nullable
        private Node stepUp(int x, int y, int z, int climb, double floor, Direction direction, PathType from) {
            Node up = super.findAcceptedNode(x, y + 1, z, climb - 1, floor, direction, from);
            if (up == null || up.costMalus < 0 || up.y != y + 1) {
                return null;
            }
            BlockPos over = new BlockPos(x - direction.getStepX(), y + 2, z - direction.getStepZ());
            BlockState state = currentContext.getBlockState(over);
            boolean open =
                state.getCollisionShape(currentContext.level(), over).isEmpty() ||
                (tearing && state.is(BlockTags.LEAVES)) ||
                (smashing && creature.canSmash(state, over));
            return open ? up : null;
        }

        // out of deep water it can pull itself up on banks that are 1 or 2 blocks higher than the surface
        @Nullable
        private Node bank(int x, int y, int z, double floor, Direction direction, PathType from) {
            BlockPos water = new BlockPos(x - direction.getStepX(), y, z - direction.getStepZ());
            if (!currentContext.getBlockState(water.below()).getFluidState().is(FluidTags.WATER)) {
                return null;
            }
            int room = Branches.room(currentContext.level(), water.getX(), y + 1, water.getZ());
            for (int up = 2; up <= 3 && room > up; up++) {
                Node top = super.findAcceptedNode(x, y + up, z, 0, floor + up, direction, from);
                if (top != null && top.y == y + up && top.costMalus >= 0) {
                    top.costMalus = Math.max(top.costMalus, up * 2);
                    return top;
                }
            }
            return null;
        }

        @Override
        public PathType getPathType(PathfindingContext context, int x, int y, int z) {
            PathType type = super.getPathType(context, x, y, z);
            if (tearing && type == PathType.WALKABLE) {
                BlockPos below = new BlockPos(x, y - 1, z);
                return context.getBlockState(below).is(BlockTags.LEAVES) ? PathType.OPEN : type;
            }
            if (tearing && type == PathType.LEAVES && !smashing) {
                BlockPos below = new BlockPos(x, y - 1, z);
                BlockState ground = context.getBlockState(below);
                boolean floor =
                    !ground.is(BlockTags.LEAVES) && !ground.getCollisionShape(context.level(), below).isEmpty();
                return floor ? PathType.WALKABLE : PathType.OPEN;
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
