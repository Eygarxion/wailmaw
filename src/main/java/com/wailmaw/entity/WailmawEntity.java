package com.wailmaw.entity;

import com.wailmaw.WailmawConfig;
import com.wailmaw.registry.ModContent;
import com.wailmaw.world.BloodStains;
import com.wailmaw.world.NightDirector;
import com.wailmaw.world.TreeFinder;
import com.wailmaw.world.TreeSpot;
import java.util.Optional;
import java.util.UUID;
import java.util.function.Function;
import javax.annotation.Nullable;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.core.particles.BlockParticleOption;
import net.minecraft.core.particles.ParticleTypes;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.network.chat.Component;
import net.minecraft.network.syncher.EntityDataAccessor;
import net.minecraft.network.syncher.EntityDataSerializers;
import net.minecraft.network.syncher.SynchedEntityData;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.sounds.SoundEvent;
import net.minecraft.tags.BlockTags;
import net.minecraft.tags.FluidTags;
import net.minecraft.util.Mth;
import net.minecraft.world.Difficulty;
import net.minecraft.world.damagesource.DamageSource;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.EntityDimensions;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.MoverType;
import net.minecraft.world.entity.OwnableEntity;
import net.minecraft.world.entity.Pose;
import net.minecraft.world.entity.TamableAnimal;
import net.minecraft.world.entity.ai.attributes.AttributeSupplier;
import net.minecraft.world.entity.ai.attributes.Attributes;
import net.minecraft.world.entity.ai.control.BodyRotationControl;
import net.minecraft.world.entity.ai.navigation.PathNavigation;
import net.minecraft.world.entity.monster.Monster;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.gameevent.GameEvent;
import net.minecraft.world.level.levelgen.Heightmap;
import net.minecraft.world.level.pathfinder.Path;
import net.minecraft.world.level.pathfinder.PathType;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.Vec3;

public class WailmawEntity extends Monster {

    private static final EntityDataAccessor<Byte> STATE = SynchedEntityData.defineId(
        WailmawEntity.class,
        EntityDataSerializers.BYTE
    );
    private static final EntityDataAccessor<Boolean> LEFT = SynchedEntityData.defineId(
        WailmawEntity.class,
        EntityDataSerializers.BOOLEAN
    );
    private static final EntityDataAccessor<Float> LOW = SynchedEntityData.defineId(
        WailmawEntity.class,
        EntityDataSerializers.FLOAT
    );
    private static final EntityDataAccessor<Float> TRUNK = SynchedEntityData.defineId(
        WailmawEntity.class,
        EntityDataSerializers.FLOAT
    );
    private static final EntityDataAccessor<Integer> WATCHED = SynchedEntityData.defineId(
        WailmawEntity.class,
        EntityDataSerializers.INT
    );
    private static final EntityDataAccessor<Boolean> SWIM = SynchedEntityData.defineId(
        WailmawEntity.class,
        EntityDataSerializers.BOOLEAN
    );
    private static final EntityDataAccessor<Optional<BlockPos>> LEDGE = SynchedEntityData.defineId(
        WailmawEntity.class,
        EntityDataSerializers.OPTIONAL_BLOCK_POS
    );
    private static final EntityDataAccessor<Direction> LEDGE_SIDE = SynchedEntityData.defineId(
        WailmawEntity.class,
        EntityDataSerializers.DIRECTION
    );

    public static final byte EVENT_CRY = 70;
    public static final byte EVENT_CLAW_RIGHT = 71;
    public static final byte EVENT_CLAW_LEFT = 72;
    public static final byte EVENT_BITE = 73;
    public static final byte EVENT_QUAD_BITE = 74;
    public static final byte EVENT_SMASH = 75;
    public static final byte EVENT_LOOK = 76;
    public static final byte EVENT_SNAP = 77;
    // same as a sprinting player
    private static final double SPRINT = 0.36056;
    private static final double ROAM_SPEED = 0.443;
    private static final double SNEAK_SPEED = 0.92;
    static final int SCREAM_TICKS = 54;
    static final int STUMBLE_TICKS = 24;
    static final int RISE_TICKS = 17;
    static final int POUNCE_TICKS = 20;
    static final int DAWN_TICKS = 68;
    static final int DEATH_TICKS = 92;
    static final int HIT_TICK = 8;

    public static Function<WailmawEntity, ClientBrain> clientBrain = e -> null;

    public interface ClientBrain {
        void tick();

        void event(byte id);

        void splash(double hard);
    }

    @Nullable
    private ClientBrain client;

    private int stateTicks;

    @Nullable
    private TreeSpot spot;

    private double ringAngle;

    @Nullable
    private UUID prey;

    private boolean ownsNight;

    private int seenTicks;
    private int hideTicks;
    private int cryTimer = 200;
    private int growlTimer = 60;
    private int relocateTimer = 2400;
    private int stareTicks;
    private int exposedTicks;
    private int aloneTicks;
    private int lookTimer = 200;
    private int attackCooldown;
    private int hitTimer = -1;
    private int repath;
    private int stumbleTimer = 160;
    private int quadTimer;
    private int lostTicks;
    private int pounceCooldown;
    private int calmTicks;
    private int roamFails;
    private int startle;
    private int cornered;
    // counts down after it found no tree to hide behind
    private int nowhere;
    // on its way to the next tree it only cares about being seen
    private int bold;
    // how often it changed trees because somebody came around the last one
    private int slips;
    // the distance he had walked when it last listened
    private float steps;
    private int chaseTicks;
    private byte attackKind;
    private final BlockSmasher smasher = new BlockSmasher(this);
    private final Branches branches = new Branches(this, smasher);
    private final Swimming swimming = new Swimming(this);
    private boolean pounceHit;

    public WailmawEntity(EntityType<? extends WailmawEntity> type, Level level) {
        super(type, level);
        xpReward = 60;
        moveControl = new HeavyMoveControl(this);
        setPathfindingMalus(PathType.WALKABLE_DOOR, 2.0F);
        setPathfindingMalus(PathType.DOOR_OPEN, 0.0F);
        setPathfindingMalus(PathType.DAMAGE_CAUTIOUS, 0.0F);
        setPathfindingMalus(PathType.DANGER_OTHER, 0.0F);
        avoidWater(true);
        getNavigation().setCanFloat(true);
        if (level.isClientSide()) {
            client = clientBrain.apply(this);
            // Entity Culling skips the client tick of hidden mobs, which muted the steps behind you
            noCulling = true;
        }
    }

    public static AttributeSupplier.Builder createAttributes() {
        return Monster.createMonsterAttributes()
            .add(Attributes.MAX_HEALTH, 480.0)
            .add(Attributes.MOVEMENT_SPEED, SPRINT)
            .add(Attributes.ATTACK_DAMAGE, 9.0)
            .add(Attributes.ATTACK_KNOCKBACK, 1.1)
            .add(Attributes.FOLLOW_RANGE, 72.0)
            .add(Attributes.KNOCKBACK_RESISTANCE, 0.9)
            .add(Attributes.STEP_HEIGHT, 1.6)
            .add(Attributes.WATER_MOVEMENT_EFFICIENCY, 0.4);
    }

    // while hunting it takes the shortest way, wet or not
    private void avoidWater(boolean avoid) {
        setPathfindingMalus(PathType.WATER, avoid ? 6.0F : 0.6F);
        setPathfindingMalus(PathType.WATER_BORDER, avoid ? 1.5F : 0.0F);
    }

    @Override
    protected void defineSynchedData(SynchedEntityData.Builder data) {
        super.defineSynchedData(data);
        data.define(STATE, (byte) 0);
        data.define(LEFT, false);
        data.define(LOW, 0.0F);
        data.define(TRUNK, 0.5F);
        data.define(WATCHED, 0);
        data.define(SWIM, false);
        data.define(LEDGE, Optional.empty());
        data.define(LEDGE_SIDE, Direction.NORTH);
    }

    @Override
    public void onSyncedDataUpdated(EntityDataAccessor<?> key) {
        super.onSyncedDataUpdated(key);
        if (STATE.equals(key)) {
            stateTicks = 0;
        }
        if (STATE.equals(key) || SWIM.equals(key) || LOW.equals(key)) {
            refreshDimensions();
        }
    }

    public WailmawState getState() {
        return WailmawState.byId(entityData.get(STATE));
    }

    public void setState(WailmawState state) {
        if (getState() != state) {
            entityData.set(STATE, (byte) state.ordinal());
            stateTicks = 0;
            refreshDimensions();
        }
    }

    public int stateTicks() {
        return stateTicks;
    }

    public boolean peeksLeft() {
        return entityData.get(LEFT);
    }

    // 0 standing, 1 crouched, 2 near the ground
    public float crouch() {
        return entityData.get(LOW);
    }

    void setLow(float low) {
        if (crouch() != low) {
            entityData.set(LOW, low);
            refreshDimensions();
        }
    }

    // in deep water, where it can't stand
    public boolean swims() {
        return entityData.get(SWIM);
    }

    Swimming swimming() {
        return swimming;
    }

    // the bank it is climbing on, out of the water
    @Nullable
    public Ledge ledge() {
        return entityData
            .get(LEDGE)
            .map(p -> Ledge.of(level(), p, entityData.get(LEDGE_SIDE)))
            .orElse(null);
    }

    void setLedge(@Nullable Ledge ledge) {
        if (ledge != null) {
            entityData.set(LEDGE_SIDE, ledge.side());
        }
        entityData.set(LEDGE, Optional.ofNullable(ledge).map(Ledge::block));
    }

    // it lands on its hands and stays on all fours for a while
    void leaveWater() {
        entityData.set(SWIM, false);
        if (getState().walking()) {
            setLow(1);
            branches.stayLow(30);
        } else if (!isInWater()) {
            quadTimer = 40 + random.nextInt(60);
            setState(WailmawState.QUAD);
        }
        repath = 0;
        refreshDimensions();
    }

    public boolean onAllFours() {
        return getState().low || (getState().walking() && crouch() >= 1);
    }

    public float trunk() {
        return entityData.get(TRUNK);
    }

    @Nullable
    public Entity watched() {
        int id = entityData.get(WATCHED);
        return id == 0 ? null : level().getEntity(id);
    }

    // slim box for walking, hits use makeBoundingBox
    @Override
    protected EntityDimensions getDefaultDimensions(Pose pose) {
        return (
            swims()
                ? EntityDimensions.scalable(0.92F, 1.4F).withEyeHeight(1.6F)
                : onAllFours()
                  ? EntityDimensions.scalable(0.92F, 1.85F).withEyeHeight(1.7F)
                  : EntityDimensions.scalable(0.92F, 2.8F).withEyeHeight(3.5F)
        ).scale(getAgeScale());
    }

    @Override
    protected AABB makeBoundingBox() {
        Vec3 p = position();
        float s = getScale();
        float w = 0.78F * s;
        WailmawState state = getState();
        if (swims() || onAllFours()) {
            float yaw = yBodyRot * Mth.DEG_TO_RAD;
            Vec3 ahead = new Vec3(-Mth.sin(yaw), 0, Mth.cos(yaw)).scale(s);
            double h = swims() ? 1.9 : state.walking() && crouch() > 1 ? 1.8 : 2.7;
            AABB box = new AABB(p.x - w, p.y, p.z - w, p.x + w, p.y + h * s, p.z + w);
            return swims()
                ? box.expandTowards(ahead).expandTowards(ahead.scale(-1.2))
                : box.expandTowards(ahead.scale(0.7));
        }
        double h = state.stalking() ? 4.2 - 1.1 * crouch() : 4.3;
        return new AABB(p.x - w, p.y, p.z - w, p.x + w, p.y + h * s, p.z + w);
    }

    @Override
    public AABB getBoundingBoxForCulling() {
        return getBoundingBox().inflate(2.6, 1.6, 2.6);
    }

    AABB slimBox(Vec3 p) {
        return getDimensions(getPose()).makeBoundingBox(p);
    }

    @Override
    public void move(MoverType type, Vec3 delta) {
        setBoundingBox(slimBox(position()));
        super.move(type, delta);
        setBoundingBox(makeBoundingBox());
    }

    // for getting out of water, the big box never fits
    @Override
    public boolean isFree(double x, double y, double z) {
        AABB box = slimBox(position()).move(x, y, z);
        return level().noCollision(this, box) && !level().containsAnyLiquid(box);
    }

    // the big box would be in the water while it still stands next to it
    @Override
    protected boolean updateInWaterStateAndDoFluidPushing() {
        setBoundingBox(slimBox(position()));
        boolean wet = super.updateInWaterStateAndDoFluidPushing();
        setBoundingBox(makeBoundingBox());
        return wet;
    }

    @Override
    protected void doWaterSplashEffect() {
        double hard = getDeltaMovement().length();
        if (level().isClientSide()) {
            if (client != null) {
                client.splash(hard);
            }
        } else if (hard > 0.1) {
            playSound(
                ModContent.SPLASH.get(),
                (float) Math.min(2.2, 0.4 + hard * 3),
                0.9F + random.nextFloat() * 0.15F
            );
        }
        gameEvent(GameEvent.SPLASH);
    }

    @Override
    protected void playSwimSound(float volume) {
        // every stroke has its own sound, see WailmawAnimator
    }

    @Override
    public void travel(Vec3 input) {
        if (swims() && isEffectiveAi()) {
            swimming.travel();
            calculateEntityAnimation(false);
        } else {
            super.travel(input);
        }
    }

    @Override
    public boolean isInWall() {
        return false;
    }

    @Override
    public boolean isPushable() {
        return !getState().stalking() && getState() != WailmawState.DAWN && super.isPushable();
    }

    @Override
    public boolean causeFallDamage(float distance, float modifier, DamageSource source) {
        return false;
    }

    @Override
    protected PathNavigation createNavigation(Level level) {
        return new WailmawNavigation(this, level);
    }

    @Override
    protected BodyRotationControl createBodyControl() {
        return new BodyRotationControl(this) {
            @Override
            public void clientTick() {
                WailmawState s = WailmawEntity.this.getState();
                boolean alert = s == WailmawState.SCREAM || s == WailmawState.SNEAK;
                float speed = s.stalking() ? 30 : s.hunting() ? 26 : alert ? 20 : 9;
                if (swims()) {
                    speed *= 0.6F;
                }
                WailmawEntity.this.yBodyRot = Mth.approachDegrees(
                    WailmawEntity.this.yBodyRot,
                    WailmawEntity.this.getYRot(),
                    speed
                );
                WailmawEntity.this.yHeadRot = Mth.rotateIfNecessary(
                    WailmawEntity.this.yHeadRot,
                    WailmawEntity.this.yBodyRot,
                    80
                );
            }
        };
    }

    @Override
    public int getMaxHeadYRot() {
        return 80;
    }

    @Override
    public int getHeadRotSpeed() {
        return 14;
    }

    @Override
    public void tick() {
        if (!level().isClientSide()) {
            boolean deep = swimming.deepEnough();
            if (deep != swims()) {
                entityData.set(SWIM, deep);
                refreshDimensions();
            }
        }
        super.tick();
        stateTicks++;
        if (level().isClientSide()) {
            if (client != null) {
                client.tick();
            }
        }
    }

    @Nullable
    public ClientBrain clientBrain() {
        return client;
    }

    @Override
    public void handleEntityEvent(byte id) {
        if (id >= EVENT_CRY && id <= EVENT_SNAP) {
            if (client != null) {
                client.event(id);
            }
        } else {
            super.handleEntityEvent(id);
        }
    }

    void broadcast(byte event) {
        level().broadcastEntityEvent(this, event);
    }

    @Override
    protected void customServerAiStep() {
        super.customServerAiStep();
        ServerLevel level = (ServerLevel) level();
        WailmawState state = getState();
        if (state != WailmawState.DAWN && !NightDirector.isNight(level)) {
            beginDawn(level);
            return;
        }
        if (attackCooldown > 0) {
            attackCooldown--;
        }
        if (pounceCooldown > 0) {
            pounceCooldown--;
        }
        if (calmTicks > 0) {
            calmTicks--;
        }
        if (isInWater() && !swims() && horizontalCollision && getDeltaMovement().y < 0.3) {
            setDeltaMovement(getDeltaMovement().x, 0.38, getDeltaMovement().z);
        }
        if (horizontalCollision && onGround() && getMoveControl().hasWanted()) {
            slideOffCorner();
        }
        if (swims() && state.low) {
            state = WailmawState.CHASE;
            setState(state);
        }
        Player player = findPlayer(level);
        LivingEntity target = getTarget();
        Entity watch = target != null ? target : player;
        entityData.set(WATCHED, watch == null ? 0 : watch.getId());
        if (player == null && target == null) {
            if (++aloneTicks > 1200) {
                discard();
                return;
            }
        } else {
            aloneTicks = 0;
        }
        switch (state) {
            case ROAM -> tickRoam(level, player);
            case SNEAK -> tickSneak(level, player);
            case PEEK, HIDE -> tickStalk(level, player);
            case SCREAM -> tickScream(level);
            case CHASE, STUMBLE, QUAD, RISE, POUNCE -> tickHunt(level, state);
            case FEED -> tickFeed(level);
            case DAWN -> tickDawn(level);
        }
    }

    // caught on a corner it would walk on the spot, so it slips into the closest gap beside it
    private void slideOffCorner() {
        double dx = Mth.clamp(getMoveControl().getWantedX() - getX(), -0.3, 0.3);
        double dz = Mth.clamp(getMoveControl().getWantedZ() - getZ(), -0.3, 0.3);
        boolean blockedX = !fits(dx, 0);
        boolean blockedZ = !fits(0, dz);
        if (!blockedX && !blockedZ) {
            return;
        }
        Vec3 v = getDeltaMovement();
        for (double s = 0.05; s < 1; s += 0.15) {
            // the side it wants to go to first
            for (int side = 1; side >= -1; side -= 2) {
                double x = side * (dx < 0 ? -s : s);
                double z = side * (dz < 0 ? -s : s);
                if (blockedZ && fits(x, 0) && fits(x, dz)) {
                    setDeltaMovement(Math.signum(x) * 0.09, v.y, v.z);
                    return;
                }
                if (blockedX && fits(0, z) && fits(dx, z)) {
                    setDeltaMovement(v.x, v.y, Math.signum(z) * 0.09);
                    return;
                }
            }
        }
    }

    // room for the body at this offset, a step up counts too
    private boolean fits(double x, double z) {
        AABB box = slimBox(position());
        double step = maxUpStep();
        return (
            level().noCollision(this, box.move(x, 0, z)) ||
            (level().noCollision(this, box.expandTowards(0, step, 0)) &&
                level().noCollision(this, box.move(x, step, z)))
        );
    }

    private boolean valid(@Nullable LivingEntity e) {
        return (
            e != null &&
            e.isAlive() &&
            e.level() == level() &&
            !(e instanceof Player p && (p.isSpectator() || (p.isCreative() && !WailmawConfig.CHASE_CREATIVE.get())))
        );
    }

    @Nullable
    private Player findPlayer(ServerLevel level) {
        Player near = level.getNearestPlayer(this, 16);
        if (near != null && near.isAlive()) {
            prey = near.getUUID();
            return near;
        }
        if (
            prey != null &&
            level.getPlayerByUUID(prey) instanceof Player p &&
            p.isAlive() &&
            !p.isSpectator() &&
            p.distanceToSqr(this) < 96 * 96
        ) {
            return p;
        }
        Player best = null;
        double bd = 80 * 80;
        for (Player p : level.players()) {
            double d = p.distanceToSqr(this);
            if (d < bd && p.isAlive() && !p.isSpectator()) {
                bd = d;
                best = p;
            }
        }
        if (best != null) {
            prey = best.getUUID();
        }
        return best;
    }

    private void face(Vec3 p, float speed) {
        float yaw = (float) (Mth.atan2(p.z - getZ(), p.x - getX()) * Mth.RAD_TO_DEG) - 90.0F;
        setYRot(Mth.approachDegrees(getYRot(), yaw, speed));
        getLookControl().setLookAt(p.x, p.y, p.z, 20, 50);
    }

    public Vec3 headPosition() {
        WailmawState s = getState();
        double yaw = yBodyRot * Mth.DEG_TO_RAD;
        double fx = -Math.sin(yaw);
        double fz = Math.cos(yaw);
        if (swims() || onAllFours()) {
            return position().add(fx * 2.2, 2.0, fz * 2.2);
        }
        if (s == WailmawState.PEEK) {
            double side = (peeksLeft() ? -1 : 1) * (trunk() + 0.42);
            double ahead = crouch() > 1 ? 1.25 : 0.85;
            return position().add(fx * ahead - fz * side, TreeSpot.headHeight(crouch()), fz * ahead + fx * side);
        }
        return position().add(fx * 1.0, 3.9, fz * 1.0);
    }

    private boolean closeEnoughToAttack(ServerLevel level, Player p) {
        double r = WailmawConfig.TRIGGER_DISTANCE.get();
        if (
            calmTicks > 0 ||
            !valid(p) ||
            Math.abs(p.getY() - getY()) > 7 ||
            Mth.square(p.getX() - getX()) + Mth.square(p.getZ() - getZ()) > r * r
        ) {
            return false;
        }
        Vec3 eye = p.getEyePosition();
        if (TreeFinder.clear(level, eye, headPosition()) || TreeFinder.clear(level, eye, position().add(0, 1.5, 0))) {
            return true;
        }
        if (spot != null) {
            double a = spot.angleTo(p.position());
            for (int i = -1; i <= 1; i++) {
                Vec3 v = spot
                    .center()
                    .add(Math.cos(a + i * 0.9) * (spot.half() + 0.4), 1.5, Math.sin(a + i * 0.9) * (spot.half() + 0.4));
                if (TreeFinder.clear(level, eye, v)) {
                    return true;
                }
            }
        }
        return false;
    }

    public void assign(Player player, @Nullable TreeSpot tree) {
        prey = player.getUUID();
        spot = tree;
        ownsNight = true;
        setPersistenceRequired();
    }

    private void pickSpot(ServerLevel level, Player player, double min) {
        Vec3 home = NightDirector.home(level, player);
        double max = Math.max(min + 8, WailmawConfig.SEARCH_RADIUS.get());
        TreeSpot old = spot;
        spot = TreeFinder.find(
            level,
            player.position(),
            home,
            min,
            max,
            random,
            t -> old == null || Math.abs(t.x() - old.x()) + Math.abs(t.z() - old.z()) > 3
        );
        roamFails = 0;
        if (spot == null) {
            spot = old;
        }
    }

    private void tickRoam(ServerLevel level, @Nullable Player player) {
        if (swimming.climbs()) {
            return;
        }
        bold--;
        // from the air there is no way to anywhere
        boolean stands = onGround() || isInWater();
        if (--nowhere < 0 && stands && tickCount % 4 == 0 && player != null && notices(level, player)) {
            if (takeCover(level, player)) {
                return;
            }
            nowhere = 40;
        }
        if (swims()) {
            setLow(0);
            if (smasher.mayTear(level)) {
                branches.brush(level);
            }
        } else if (branches.tick(level)) {
            return;
        }
        if (player == null) {
            wander(level);
            return;
        }
        if (nowhere >= 0 && closeEnoughToAttack(level, player)) {
            beginScream(level, player);
            return;
        }
        ambience(level, 160, 300);
        if (spot == null) {
            if (stateTicks % 40 == 5) {
                pickSpot(level, player, 12);
            }
            wander(level);
            return;
        }
        if (stareTicks > 0) {
            stareTicks--;
            getNavigation().stop();
            face(player.getEyePosition(), 6);
            return;
        }
        if (tickCount % 10 == 0 && lookTimer <= 0 && Sight.sees(level, player, headPosition(), 0.95)) {
            stareTicks = 30 + random.nextInt(30);
            lookTimer = 200;
            return;
        }
        lookTimer--;
        Vec3 goal = spot.behind(level, player.position());
        if (goal == null) {
            spot = null;
            return;
        }
        if (arrives(level, player, goal, ROAM_SPEED, 40)) {
            return;
        }
        boolean slow = stateTicks > 1500 || roamFails > 6;
        if (slow && stateTicks % 20 == 0 && !Sight.anyoneSees(level, this)) {
            moveTo(goal);
            beginStalk(level, player);
        }
    }

    // it knows about somebody long before he stands in front of it
    private boolean notices(ServerLevel level, Player p) {
        double d = Math.sqrt(p.distanceToSqr(this));
        double far = WailmawConfig.NOTICE_DISTANCE.get();
        boolean walks = p.walkDist - steps > 0.3F && !p.isCrouching();
        steps = p.walkDist;
        // steps can be heard through anything
        if (bold <= 0 && d < far * (!walks ? 0.16 : p.isSprinting() ? 0.66 : 0.45)) {
            return true;
        }
        Vec3 eye = p.getEyePosition();
        return (
            d < far &&
            (d < (bold > 0 ? 10 : far / 2) || Sight.facing(p, position().add(0, 2.5, 0), 0.5)) &&
            (TreeFinder.clear(level, eye, headPosition()) || TreeFinder.clear(level, eye, position().add(0, 1.8, 0)))
        );
    }

    private boolean takeCover(ServerLevel level, Player from) {
        Vec3 him = from.position();
        double close = Math.min(5, Math.sqrt(from.distanceToSqr(this)) - 1);
        TreeSpot tree = TreeFinder.cover(level, position(), him, 24, stand -> {
            Path path = getNavigation().createPath(stand.x, stand.y, stand.z, 0);
            if (path == null || !path.canReach()) {
                return false;
            }
            for (int i = 0; i < path.getNodeCount(); i++) {
                if (path.getNodePos(i).getBottomCenter().distanceTo(him) < close) {
                    return false;
                }
            }
            return true;
        });
        if (tree == null) {
            return false;
        }
        spot = tree;
        roamFails = 0;
        cornered = 0;
        stareTicks = 0;
        startle = 5 + random.nextInt(7);
        getNavigation().stop();
        setState(WailmawState.SNEAK);
        return true;
    }

    // a moment of standing still, then it is gone behind the next tree
    private void tickSneak(ServerLevel level, @Nullable Player player) {
        if (swimming.climbs()) {
            return;
        }
        Vec3 goal = spot == null || player == null ? null : spot.behind(level, player.position());
        if (goal == null || stateTicks > 400) {
            spot = null;
            setState(WailmawState.ROAM);
            return;
        }
        if (!swims()) {
            branches.hurry(level);
        } else if (smasher.mayTear(level)) {
            branches.brush(level);
        }
        cornered = player.distanceToSqr(this) < 9 ? cornered + 1 : Math.max(0, cornered - 1);
        if (cornered > 20 && valid(player)) {
            beginScream(level, player);
            return;
        }
        if (stateTicks < startle) {
            face(player.getEyePosition(), 14);
            return;
        }
        // over its shoulder
        getLookControl().setLookAt(player, 30, 50);
        if (arrives(level, player, goal, SNEAK_SPEED, 10)) {
            return;
        }
        if ((roamFails > 4 || stateTicks > 200) && stateTicks % 20 == 0 && !Sight.anyoneSees(level, this)) {
            moveTo(goal);
            beginStalk(level, player);
        }
    }

    private boolean arrives(ServerLevel level, Player player, Vec3 goal, double speed, int often) {
        double d = Math.sqrt(Mth.square(goal.x - getX()) + Mth.square(goal.z - getZ()));
        if (d < 1.1 && Math.abs(goal.y - getY()) < 2) {
            beginStalk(level, player);
            return true;
        }
        if (getNavigation().isDone() || stateTicks % often == 0) {
            if (!getNavigation().moveTo(goal.x, goal.y, goal.z, 0, speed)) {
                roamFails++;
            }
        }
        if (d < 2.6 && getNavigation().isDone()) {
            getMoveControl().setWantedPosition(goal.x, goal.y, goal.z, speed);
        }
        return false;
    }

    private void wander(ServerLevel level) {
        if (!getNavigation().isDone() || random.nextInt(swims() ? 10 : 60) > 0) {
            return;
        }
        if (random.nextInt(3) == 0 && !swims()) {
            broadcast(EVENT_LOOK);
            playSound(ModContent.SNIFF.get(), 1.2F, 1);
            return;
        }
        double a = random.nextDouble() * Math.PI * 2;
        double r = (swims() ? 12 : 6) + random.nextDouble() * 10;
        int x = Mth.floor(getX() + Math.cos(a) * r);
        int z = Mth.floor(getZ() + Math.sin(a) * r);
        int y = level.getHeight(Heightmap.Types.MOTION_BLOCKING_NO_LEAVES, x, z);
        // out of the water it only goes in for a reason
        if (level.getFluidState(new BlockPos(x, y - 1, z)).isEmpty() || random.nextInt(8) == 0) {
            getNavigation().moveTo(x + 0.5, y, z + 0.5, ROAM_SPEED);
        }
    }

    private void ambience(ServerLevel level, int min, int max) {
        if (--growlTimer <= 0) {
            growlTimer = min + random.nextInt(Math.max(1, max - min));
            playSound(ModContent.IDLE.get(), 1.5F, 0.94F + random.nextFloat() * 0.12F);
        }
    }

    private void beginStalk(ServerLevel level, Player player) {
        getNavigation().stop();
        setState(WailmawState.HIDE);
        hideTicks = 50 + random.nextInt(50);
        seenTicks = 0;
        exposedTicks = 0;
        ringAngle = spot.angleTo(position());
        relocateTimer = 1500 + random.nextInt(1800);
        cryTimer = 80 + random.nextInt(120);
        branches.letGo();
        setLow(crouchHere(level));
        entityData.set(TRUNK, (float) spot.half());
        chooseSide(level, player);
    }

    private float crouchHere(ServerLevel level) {
        return TreeSpot.crouch(TreeSpot.room(level, spot.x(), spot.z(), Mth.floor(getY() + 0.3), Branches.TALL));
    }

    private void chooseSide(ServerLevel level, Player player) {
        double a = spot.angleTo(player.position()) + Math.PI;
        boolean right = sideFree(level, a + 0.9);
        boolean left = sideFree(level, a - 0.9);
        if (right && left) {
            Vec3 eye = player.getEyePosition();
            boolean r = TreeFinder.clear(level, spot.head(position(), eye, false), eye);
            boolean l = TreeFinder.clear(level, spot.head(position(), eye, true), eye);
            if (r != l) {
                right = r;
                left = l;
            }
        }
        entityData.set(LEFT, left && (!right || random.nextBoolean()));
    }

    private boolean sideFree(ServerLevel level, double angle) {
        Vec3 v = spot.at(level, angle);
        return v != null;
    }

    private void tickStalk(ServerLevel level, @Nullable Player player) {
        if (
            spot == null ||
            player == null ||
            !level.getBlockState(BlockPos.containing(spot.x() - 0.1, spot.y() + 1.1, spot.z() - 0.1)).is(BlockTags.LOGS)
        ) {
            setState(WailmawState.ROAM);
            spot = null;
            return;
        }
        if (closeEnoughToAttack(level, player)) {
            beginScream(level, player);
            return;
        }
        boolean hiding = getState() == WailmawState.HIDE;
        double dist = Math.sqrt(player.distanceToSqr(this));

        double off = keepTrunkBetween(level, player, hiding);
        if (stateTicks % 10 == 0) {
            setLow(crouchHere(level));
        }
        face(player.getEyePosition(), 25);

        Vec3 head = headPosition();
        boolean outside = Sight.outdoors(level, player) && dist < 52;
        int threat = 0;
        if (outside && Sight.facing(player, position().add(0, 2.5, 0), 0.30)) {
            threat = 2;
        } else if (Sight.sees(level, player, head, 0.93)) {
            threat = 1;
        }
        if (hiding) {
            if (threat == 2) {
                hideTicks = Math.max(hideTicks, 45 + random.nextInt(30));
            } else if (threat == 1) {
                hideTicks = Math.max(hideTicks, 25);
            } else {
                hideTicks--;
            }
            if (hideTicks <= 0) {
                chooseSide(level, player);
                seenTicks = 0;
                setState(WailmawState.PEEK);
            }
            exposedTicks =
                Math.abs(off) > 1.0 && dist < 14 && Sight.sees(level, player, position().add(0, 1.8, 0), 0.6)
                    ? exposedTicks + 1
                    : 0;
            if (exposedTicks > 12 && valid(player)) {
                exposedTicks = 0;
                if (slips < 2 && takeCover(level, player)) {
                    slips++;
                    return;
                }
                if (calmTicks <= 0) {
                    beginScream(level, player);
                    return;
                }
            }
        } else {
            seenTicks = Math.max(0, seenTicks + (threat == 2 ? 4 : threat == 1 ? 1 : -1));
            if (seenTicks > 30) {
                hideTicks = 90 + random.nextInt(110);
                setState(WailmawState.HIDE);
            }
        }

        if (--cryTimer <= 0) {
            cry(level, dist);
            int lo = WailmawConfig.CRY_MIN.get() * 20;
            int hi = Math.max(lo + 20, WailmawConfig.CRY_MAX.get() * 20);
            cryTimer = lo + random.nextInt(hi - lo);
            if (outside) {
                cryTimer = (cryTimer * 6) / 10;
            }
        }
        if (--relocateTimer <= 0 && threat == 0 && !outside) {
            relocateTimer = 1500 + random.nextInt(1800);
            if (!Sight.anyoneSees(level, this)) {
                pickSpot(level, player, 10);
                slips = 0;
                bold = 600;
                setState(WailmawState.ROAM);
            }
        }
    }

    private double keepTrunkBetween(ServerLevel level, Player player, boolean hiding) {
        double want = spot.angleTo(player.position()) + Math.PI;
        double off = Mth.wrapDegrees((want - ringAngle) * Mth.RAD_TO_DEG) * Mth.DEG_TO_RAD;
        double max = hiding ? 0.16 : 0.045;
        if (Math.abs(off) > (hiding ? 0.02 : 0.05)) {
            double next = ringAngle + Math.clamp(off, -max, max);
            if (spot.at(level, next) != null) {
                ringAngle = next;
            }
        }
        Vec3 stand = spot.at(level, ringAngle);
        if (stand != null) {
            Vec3 to = stand.subtract(position());
            double len = to.horizontalDistance();
            Vec3 step = len > 0.35 ? new Vec3((to.x / len) * 0.35, to.y, (to.z / len) * 0.35) : to;
            setPos(position().add(step));
            setDeltaMovement(Vec3.ZERO);
            setOnGround(true);
        }
        return off;
    }

    private void cry(ServerLevel level, double dist) {
        SoundEvent s = random.nextInt(4) == 0 ? ModContent.WAIL.get() : ModContent.HELP.get();
        playSound(s, WailmawConfig.CRY_VOLUME.get().floatValue(), 0.96F + random.nextFloat() * 0.08F);
        broadcast(EVENT_CRY);
    }

    private void beginScream(ServerLevel level, LivingEntity target) {
        setTarget(target);
        getNavigation().stop();
        branches.letGo();
        avoidWater(false);
        setState(WailmawState.SCREAM);
        playSound(ModContent.SCREAM.get(), 4.0F, 1.0F);
        if (spot != null) {
            ringAngle = spot.angleTo(position());
        }
    }

    private void tickScream(ServerLevel level) {
        LivingEntity target = getTarget();
        if (!valid(target)) {
            giveUp();
            return;
        }
        if (spot != null && stateTicks <= 13 && spot.center().distanceToSqr(position()) < 9) {
            double goal = spot.angleTo(target.position()) + (peeksLeft() ? -1.25 : 1.25);
            double off = Mth.wrapDegrees((goal - ringAngle) * Mth.RAD_TO_DEG) * Mth.DEG_TO_RAD;
            ringAngle += Math.clamp(off, -0.2, 0.2);
            Vec3 stand = spot.at(level, ringAngle);
            if (stand != null) {
                setPos(stand);
            }
        }
        setDeltaMovement(getDeltaMovement().multiply(0.5, 1, 0.5));
        face(target.getEyePosition(), 20);
        if (stateTicks == 13 && !swims()) {
            level.sendParticles(
                new BlockParticleOption(ParticleTypes.BLOCK, Blocks.OAK_LEAVES.defaultBlockState()),
                getX(),
                getY() + 2.5,
                getZ(),
                40,
                1.2,
                1.2,
                1.2,
                0.1
            );
            smasher.tearBranches(level, target.position());
        }
        if (stateTicks >= SCREAM_TICKS) {
            beginChase();
        }
    }

    private void beginChase() {
        setState(WailmawState.CHASE);
        setLow(0);
        stumbleTimer = 90 + random.nextInt(140);
        attackCooldown = 6;
        lostTicks = 0;
        chaseTicks = 0;
        repath = 0;
        growlTimer = 30;
    }

    private void tickHunt(ServerLevel level, WailmawState state) {
        LivingEntity target = getTarget();
        if (!valid(target)) {
            if (target != null && target.isDeadOrDying() && target.distanceToSqr(this) < 64) {
                beginFeed();
            } else {
                giveUp();
            }
            return;
        }
        chaseTicks++;
        if (smasher.mayTear(level)) {
            branches.brush(level);
        }
        double dist = Math.sqrt(target.distanceToSqr(this));
        double base = state == WailmawState.QUAD ? WailmawConfig.QUAD_SPEED.get() : WailmawConfig.RUN_SPEED.get();
        double speed = Math.sqrt(base); // distance per tick grows with the square of this
        if (state == WailmawState.STUMBLE) {
            int t = stateTicks;
            speed *= t < 7 ? 0.9 : t < 15 ? 0.35 : 0.5 + (t - 15) * 0.055;
        } else if (state == WailmawState.RISE) {
            speed *= 0.85;
        }

        if (state != WailmawState.POUNCE) {
            if (--repath <= 0) {
                repath = dist > 18 ? 12 : 6;
                Path path = getNavigation().createPath(target, 0);
                boolean reaches = path != null && getNavigation().moveTo(path, speed) && path.canReach();
                lostTicks = reaches || dist < 4 ? 0 : lostTicks + repath;
            }
            getNavigation().setSpeedModifier(speed);
            boolean sees = hasLineOfSight(target);
            if (swims()) {
                if (swimming.follow(target, sees)) {
                    getNavigation().stop();
                    repath = 3;
                    lostTicks = 0;
                    if (dist < 3) {
                        face(target.position(), 14);
                    }
                }
            } else if (sees) {
                double dy = Math.abs(target.getY() - getY());
                if (dist < 1.7 && dy < 1.7) {
                    // don't stand on top of the player
                    getNavigation().stop();
                    repath = 3;
                    face(target.position(), 16);
                } else if (
                    (dist < 5 && dy < 1.7 && !lavaBefore(target.position())) ||
                    (dist < 22 && ((WailmawNavigation) getNavigation()).straight(target.position()))
                ) {
                    getMoveControl().setWantedPosition(target.getX(), target.getY(), target.getZ(), speed);
                }
            }
            getLookControl().setLookAt(target.getX(), target.getEyeY(), target.getZ(), 30, 50);
            smasher.smashAhead(level, target);
            attack(level, target, dist, state);
        }

        if (--growlTimer <= 0) {
            growlTimer = 45 + random.nextInt(50);
            playSound(ModContent.CHASE.get(), 2.2F, 0.92F + random.nextFloat() * 0.16F);
        }

        switch (state) {
            case CHASE -> {
                boolean running = getDeltaMovement().horizontalDistanceSqr() > 0.015 && !isInWater() && !swims();
                if (!swims() && smasher.needsToDuck(level)) {
                    quadTimer = 60 + random.nextInt(60);
                    setState(WailmawState.QUAD);
                } else if (running && onGround() && --stumbleTimer <= 0 && dist > 3.5 && hitTimer < 0) {
                    setState(WailmawState.STUMBLE);
                    playSound(ModContent.STUMBLE.get(), 2.0F, 0.95F + random.nextFloat() * 0.1F);
                    playSound(ModContent.HURT.get(), 1.6F, 0.8F);
                }
            }
            case STUMBLE -> {
                if (stateTicks >= STUMBLE_TICKS) {
                    quadTimer = 130 + random.nextInt(170);
                    setState(WailmawState.QUAD);
                }
            }
            case QUAD -> {
                quadTimer--;
                if (
                    pounceCooldown <= 0 &&
                    dist > 3.6 &&
                    dist < 7.5 &&
                    onGround() &&
                    !isInWater() &&
                    hitTimer < 0 &&
                    random.nextInt(12) == 0 &&
                    hasLineOfSight(target) &&
                    !smasher.needsToDuck(level)
                ) {
                    setState(WailmawState.POUNCE);
                    pounceHit = false;
                    getNavigation().stop();
                } else if (((quadTimer <= 0 && dist > 3) || isInWater()) && !smasher.needsToDuck(level)) {
                    setState(WailmawState.RISE);
                }
            }
            case RISE -> {
                if (stateTicks >= RISE_TICKS) {
                    stumbleTimer = 110 + random.nextInt(170);
                    setState(WailmawState.CHASE);
                }
            }
            case POUNCE -> tickPounce(level, target, dist);
        }

        if (dist > 60 || lostTicks > 500 || chaseTicks > 20 * 180) {
            giveUp();
        }
    }

    private boolean lavaBefore(Vec3 to) {
        for (double t = 0; t <= 1; t += 0.2) {
            BlockPos p = BlockPos.containing(position().lerp(to, t).add(0, 0.3, 0));
            if (level().getFluidState(p).is(FluidTags.LAVA) || level().getFluidState(p.below()).is(FluidTags.LAVA)) {
                return true;
            }
        }
        return false;
    }

    private void tickPounce(ServerLevel level, LivingEntity target, double dist) {
        face(target.getEyePosition(), stateTicks < 6 ? 30 : 8);
        if (stateTicks == 5) {
            Vec3 lead = target
                .position()
                .add(target.getDeltaMovement().multiply(7, 0, 7))
                .subtract(position());
            double h = Math.max(0.1, lead.horizontalDistance());
            double v = Math.min(0.95, h * 0.105 + 0.12);
            setDeltaMovement((lead.x / h) * v, 0.40 + Math.clamp(lead.y * 0.08, 0, 0.3), (lead.z / h) * v);
            hasImpulse = true;
            playSound(ModContent.ATTACK.get(), 1.4F, 0.85F);
            playSound(ModContent.SNARL.get(), 2.0F, 0.95F);
        }
        if (stateTicks >= 8 && !pounceHit && dist < 3.0) {
            pounceHit = true;
            strike(level, target, 1.25F);
        }
        if (stateTicks >= POUNCE_TICKS) {
            pounceCooldown = 110 + random.nextInt(80);
            attackCooldown = 12;
            repath = 0;
            setState(WailmawState.QUAD);
        }
    }

    private void attack(ServerLevel level, LivingEntity target, double dist, WailmawState state) {
        double reach = (swims() ? 3.2 : 2.5) + target.getBbWidth() * 0.5;
        if (hitTimer >= 0) {
            if (--hitTimer < 0) {
                Vec3 to = target.position().subtract(position());
                float yaw = yBodyRot * Mth.DEG_TO_RAD;
                double ahead = (-Mth.sin(yaw) * to.x + Mth.cos(yaw) * to.z) / Math.max(0.01, to.horizontalDistance());
                if (
                    dist < reach + 0.9 && Math.abs(to.y) < 3.6 && (ahead > 0.1 || dist < 1.4) && hasLineOfSight(target)
                ) {
                    strike(level, target, 1);
                    if (attackKind == EVENT_BITE || attackKind == EVENT_QUAD_BITE) {
                        playSound(ModContent.BITE.get(), 1.8F, 0.95F + random.nextFloat() * 0.1F);
                    }
                }
            }
        } else if (
            attackCooldown <= 0 &&
            dist < reach &&
            state != WailmawState.STUMBLE &&
            state != WailmawState.RISE &&
            Math.abs(target.getY() - getY()) < 3.6 &&
            hasLineOfSight(target)
        ) {
            int r = random.nextInt(5);
            attackKind =
                state == WailmawState.QUAD
                    ? EVENT_QUAD_BITE
                    : r < 2
                      ? EVENT_CLAW_RIGHT
                      : r < 4
                        ? EVENT_CLAW_LEFT
                        : EVENT_BITE;
            broadcast(attackKind);
            playSound(ModContent.ATTACK.get(), 1.2F, 0.92F + random.nextFloat() * 0.16F);
            playSound(ModContent.SNARL.get(), 1.8F, 0.92F + random.nextFloat() * 0.16F);
            hitTimer = HIT_TICK;
            attackCooldown = 24 + random.nextInt(8);
        }
    }

    // a damage type json would bring up the experimental world warning
    public DamageSource mauling() {
        return new DamageSource(damageSources().mobAttack(this).typeHolder(), this) {
            @Override
            public Component getLocalizedDeathMessage(LivingEntity victim) {
                return Component.translatable(
                    "death.attack.wailmaw_mauled",
                    victim.getDisplayName(),
                    WailmawEntity.this.getDisplayName()
                );
            }
        };
    }

    private void strike(ServerLevel level, LivingEntity target, float factor) {
        DamageSource source = mauling();
        if (target.hurt(source, WailmawConfig.ATTACK_DAMAGE.get().floatValue() * factor)) {
            float yaw = getYRot() * Mth.DEG_TO_RAD;
            target.knockback(getKnockback(target, source) * 0.5F, Mth.sin(yaw), -Mth.cos(yaw));
            setDeltaMovement(getDeltaMovement().multiply(0.6, 1, 0.6));
            setLastHurtMob(target);
            level.sendParticles(
                new BlockParticleOption(ParticleTypes.BLOCK, Blocks.REDSTONE_BLOCK.defaultBlockState()),
                target.getX(),
                target.getY(0.6),
                target.getZ(),
                14,
                0.25,
                0.3,
                0.25,
                0.12
            );
            if (random.nextFloat() < WailmawConfig.HIT_BLOOD_CHANCE.get()) {
                BloodStains.splatter(level, target.blockPosition(), 1, 1, random);
            }
            if (target.isDeadOrDying()) {
                if (target instanceof OwnableEntity || target instanceof TamableAnimal) {
                    beginFeed();
                } else if (target instanceof Player) {
                    BloodStains.splatter(level, target.blockPosition(), 6, 2, random);
                    beginFeed();
                }
            }
        }
    }

    public boolean maySmash() {
        return getState().hunting() && WailmawConfig.BREAK_BLOCKS.get();
    }

    // leaves at any time, the rest only while it hunts
    boolean mayTear() {
        return level() instanceof ServerLevel level && smasher.mayTear(level);
    }

    public boolean canSmash(BlockState state, BlockPos pos) {
        return !state.isAir() && state.is(ModContent.SMASHABLE) && state.getDestroySpeed(level(), pos) >= 0;
    }

    private void giveUp() {
        setTarget(null);
        getNavigation().stop();
        hitTimer = -1;
        smasher.cancel();
        calmTicks = 300;
        slips = 0;
        spot = null;
        swimming.surface();
        avoidWater(true);
        setLow(0);
        setState(WailmawState.ROAM);
    }

    public void beginFeed() {
        if (swims()) {
            giveUp();
            return;
        }
        getNavigation().stop();
        setDeltaMovement(Vec3.ZERO);
        hitTimer = -1;
        setState(WailmawState.FEED);
    }

    private void tickFeed(ServerLevel level) {
        setDeltaMovement(getDeltaMovement().multiply(0.2, 1, 0.2));
        if (stateTicks % 56 == 6) {
            playSound(ModContent.FEED.get(), 1.6F, 0.95F + random.nextFloat() * 0.1F);
        }
        Player near = findPlayer(level);
        boolean disturbed =
            near != null && valid(near) && near.distanceToSqr(this) < 49 && stateTicks > 30 && hasLineOfSight(near);
        if (disturbed) {
            calmTicks = 0;
            beginScream(level, near);
        } else if (stateTicks > 280) {
            giveUp();
        }
    }

    private void beginDawn(ServerLevel level) {
        boolean somebody = false;
        for (Player p : level.players()) {
            somebody |= p.distanceToSqr(this) < 80 * 80;
        }
        if (!somebody) {
            discard();
            return;
        }
        getNavigation().stop();
        setTarget(null);
        setState(WailmawState.DAWN);
        playSound(ModContent.DAWN.get(), 2.0F, 1);
        if (spot != null && WailmawConfig.LEAVE_BLOOD.get() && random.nextInt(3) > 0) {
            BloodStains.traces(level, spot, position(), random);
        }
    }

    private void tickDawn(ServerLevel level) {
        setDeltaMovement(0, Math.min(0, getDeltaMovement().y), 0);
        if (swims()) {
            if (stateTicks > 8 && stateTicks % 2 == 0) {
                double y = getY() + 1.3;
                level.sendParticles(ParticleTypes.BUBBLE_POP, getX(), y, getZ(), 5, 0.7, 0.05, 0.7, 0.01);
                level.sendParticles(ParticleTypes.SPLASH, getX(), y, getZ(), 9, 0.8, 0.05, 0.8, 0.1);
            }
        } else if (stateTicks > 32 && stateTicks % 2 == 0) {
            BlockPos below = BlockPos.containing(getX(), getY() - 0.3, getZ());
            BlockState ground = level.getBlockState(below);
            level.sendParticles(
                new BlockParticleOption(ParticleTypes.BLOCK, ground.isAir() ? Blocks.DIRT.defaultBlockState() : ground),
                getX(),
                getY() + 0.1,
                getZ(),
                14,
                0.6,
                0.1,
                0.6,
                0.08
            );
        }
        if (stateTicks >= DAWN_TICKS) {
            discard();
        }
    }

    @Override
    public boolean hurt(DamageSource source, float damage) {
        boolean hurt = super.hurt(source, damage);
        if (hurt && isAlive() && level() instanceof ServerLevel level) {
            Entity by = source.getEntity();
            WailmawState s = getState();
            if (by instanceof LivingEntity living && valid(living) && living != this) {
                if (s.walking() || s.stalking() || s == WailmawState.FEED) {
                    calmTicks = 0;
                    beginScream(level, living);
                } else if (
                    s.hunting() &&
                    living.distanceToSqr(this) < 16 &&
                    !(getTarget() instanceof Player && !(living instanceof Player) && random.nextInt(3) > 0)
                ) {
                    setTarget(living);
                }
            }
        }
        return hurt;
    }

    @Override
    protected void tickDeath() {
        deathTime++;
        setDeltaMovement(0, getDeltaMovement().y, 0);
        if (deathTime >= DEATH_TICKS && level() instanceof ServerLevel level && !isRemoved()) {
            if (swims()) {
                level.sendParticles(ParticleTypes.BUBBLE_POP, getX(), getY() + 1.3, getZ(), 40, 1.0, 0.05, 1.0, 0.02);
                level.sendParticles(ParticleTypes.BUBBLE, getX(), getY() - 2.2, getZ(), 120, 1.0, 1.2, 1.0, 0.1);
                remove(Entity.RemovalReason.KILLED);
                return;
            }
            level.sendParticles(
                new BlockParticleOption(ParticleTypes.BLOCK, Blocks.ACACIA_WOOD.defaultBlockState()),
                getX(),
                getY() + 0.5,
                getZ(),
                90,
                1.0,
                0.3,
                1.0,
                0.05
            );
            level.sendParticles(ParticleTypes.LARGE_SMOKE, getX(), getY() + 0.5, getZ(), 30, 1.0, 0.3, 1.0, 0.02);
            remove(Entity.RemovalReason.KILLED);
        }
    }

    @Override
    protected SoundEvent getHurtSound(DamageSource source) {
        return ModContent.HURT.get();
    }

    @Override
    protected SoundEvent getDeathSound() {
        return ModContent.DEATH.get();
    }

    @Override
    protected float getSoundVolume() {
        return 2.0F;
    }

    @Override
    protected void playStepSound(BlockPos pos, BlockState state) {
        // steps are played on the client, see WailmawAnimator
    }

    @Override
    public boolean removeWhenFarAway(double distSqr) {
        return false;
    }

    @Override
    public boolean requiresCustomPersistence() {
        return true;
    }

    @Override
    public void checkDespawn() {
        if (level().getDifficulty() == Difficulty.PEACEFUL) {
            discard();
        } else {
            noActionTime = 0;
        }
    }

    // otherwise you can't sleep while it watches
    @Override
    public boolean isPreventingPlayerRest(Player player) {
        return getState().hunting() || getState() == WailmawState.SCREAM;
    }

    @Override
    public boolean canBeLeashed() {
        return false;
    }

    @Override
    public void addAdditionalSaveData(CompoundTag out) {
        super.addAdditionalSaveData(out);
        if (prey != null) {
            out.putUUID("prey", prey);
        }
        out.putBoolean("owns_night", ownsNight);
    }

    @Override
    public void readAdditionalSaveData(CompoundTag in) {
        super.readAdditionalSaveData(in);
        prey = in.hasUUID("prey") ? in.getUUID("prey") : null;
        ownsNight = in.getBoolean("owns_night");
    }

    public boolean stalkNow(ServerLevel level, Player player) {
        prey = player.getUUID();
        pickSpot(level, player, 9);
        Vec3 p = spot == null ? null : spot.behind(level, player.position());
        if (p == null) {
            return false;
        }
        moveTo(p);
        beginStalk(level, player);
        return true;
    }

    public void huntNow(ServerLevel level, LivingEntity target) {
        calmTicks = 0;
        beginScream(level, target);
    }

    public void forceState(WailmawState state) {
        if (state == WailmawState.STUMBLE) {
            playSound(ModContent.STUMBLE.get(), 2.0F, 1);
        }
        quadTimer = 200;
        setState(state);
    }
}
