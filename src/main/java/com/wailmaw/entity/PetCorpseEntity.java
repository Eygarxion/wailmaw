package com.wailmaw.entity;

import com.wailmaw.registry.ModContent;
import com.wailmaw.world.BloodStains;
import com.wailmaw.world.NightDirector;
import java.util.Locale;
import net.minecraft.core.BlockPos;
import net.minecraft.core.particles.BlockParticleOption;
import net.minecraft.core.particles.ParticleTypes;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.network.chat.Component;
import net.minecraft.network.syncher.EntityDataAccessor;
import net.minecraft.network.syncher.EntityDataSerializers;
import net.minecraft.network.syncher.SynchedEntityData;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.sounds.SoundSource;
import net.minecraft.tags.ItemTags;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.InteractionResult;
import net.minecraft.world.damagesource.DamageSource;
import net.minecraft.world.entity.AgeableMob;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.MoverType;
import net.minecraft.world.entity.OwnableEntity;
import net.minecraft.world.entity.TamableAnimal;
import net.minecraft.world.entity.animal.Cat;
import net.minecraft.world.entity.animal.Parrot;
import net.minecraft.world.entity.animal.Wolf;
import net.minecraft.world.entity.animal.horse.AbstractHorse;
import net.minecraft.world.entity.animal.horse.Donkey;
import net.minecraft.world.entity.animal.horse.Horse;
import net.minecraft.world.entity.animal.horse.Mule;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.phys.AABB;

public class PetCorpseEntity extends Entity {

    private static final EntityDataAccessor<String> KIND = SynchedEntityData.defineId(
        PetCorpseEntity.class,
        EntityDataSerializers.STRING
    );
    private static final EntityDataAccessor<String> TEXTURE = SynchedEntityData.defineId(
        PetCorpseEntity.class,
        EntityDataSerializers.STRING
    );
    private static final EntityDataAccessor<Integer> COLLAR = SynchedEntityData.defineId(
        PetCorpseEntity.class,
        EntityDataSerializers.INT
    );
    private static final EntityDataAccessor<Float> SIZE = SynchedEntityData.defineId(
        PetCorpseEntity.class,
        EntityDataSerializers.FLOAT
    );
    private int hits;

    public PetCorpseEntity(EntityType<? extends PetCorpseEntity> type, Level level) {
        super(type, level);
    }

    public static boolean isPet(LivingEntity e) {
        return (
            e instanceof OwnableEntity o &&
            o.getOwnerUUID() != null &&
            (e instanceof TamableAnimal t ? t.isTame() : !(e instanceof AbstractHorse h) || h.isTamed())
        );
    }

    public static void leave(ServerLevel level, LivingEntity pet, WailmawEntity killer) {
        PetCorpseEntity c = ModContent.PET_CORPSE.get().create(level);
        if (c == null) {
            return;
        }
        String kind = "generic";
        String texture = "";
        int collar = -1;
        if (pet instanceof Wolf w) {
            kind = "wolf";
            texture = w.getTexture().toString();
            collar = w.getCollarColor().getId();
        } else if (pet instanceof Cat cat) {
            kind = "cat";
            texture = cat.getTextureId().toString();
            collar = cat.getCollarColor().getId();
        } else if (pet instanceof Parrot p) {
            kind = "parrot";
            texture =
                "minecraft:textures/entity/parrot/parrot_" +
                (p.getVariant() == Parrot.Variant.GRAY ? "grey" : p.getVariant().getSerializedName()) +
                ".png";
        } else if (pet instanceof Horse h) {
            kind = "horse";
            texture =
                "minecraft:textures/entity/horse/horse_" +
                h.getVariant().getSerializedName().toLowerCase(Locale.ROOT).replace("dark_brown", "darkbrown") +
                ".png";
        } else if (pet instanceof Donkey || pet instanceof Mule) {
            kind = "horse";
            texture = "minecraft:textures/entity/horse/" + (pet instanceof Mule ? "mule" : "donkey") + ".png";
        }
        c.entityData.set(KIND, kind);
        c.entityData.set(TEXTURE, texture);
        c.entityData.set(COLLAR, collar);
        c.entityData.set(
            SIZE,
            (pet instanceof AgeableMob a && a.isBaby() ? 0.55F : 1.0F) *
                (kind.equals("generic") ? Math.clamp(pet.getBbWidth() / 0.7F, 0.5F, 2.2F) : 1.0F)
        );
        if (pet.hasCustomName()) {
            c.setCustomName(pet.getCustomName());
        }
        c.moveTo(pet.getX(), pet.getY(), pet.getZ(), pet.getYRot(), 0);
        level.addFreshEntity(c);
        BloodStains.kill(
            level,
            BlockPos.containing(pet.getX(), pet.getY() + 0.2, pet.getZ()),
            killer.position(),
            level.getRandom()
        );
        level.sendParticles(
            new BlockParticleOption(ParticleTypes.BLOCK, Blocks.REDSTONE_BLOCK.defaultBlockState()),
            pet.getX(),
            pet.getY() + 0.4,
            pet.getZ(),
            40,
            0.4,
            0.3,
            0.4,
            0.15
        );
        NightDirector.clearAway(pet); // no normal death animation
    }

    @Override
    protected void defineSynchedData(SynchedEntityData.Builder data) {
        data.define(KIND, "wolf");
        data.define(TEXTURE, "");
        data.define(COLLAR, -1);
        data.define(SIZE, 1.0F);
    }

    public String kind() {
        return entityData.get(KIND);
    }

    public String texture() {
        return entityData.get(TEXTURE);
    }

    // dye id, -1 = none
    public int collar() {
        return entityData.get(COLLAR);
    }

    public float size() {
        return entityData.get(SIZE);
    }

    public void describe(String kind, String texture, int collar, float size) {
        entityData.set(KIND, kind);
        entityData.set(TEXTURE, texture);
        entityData.set(COLLAR, collar);
        entityData.set(SIZE, size);
    }

    @Override
    public void tick() {
        super.tick();
        if (!isNoGravity()) {
            setDeltaMovement(getDeltaMovement().add(0, isInWater() ? -0.005 : -0.04, 0));
        }
        move(MoverType.SELF, getDeltaMovement());
        setDeltaMovement(getDeltaMovement().multiply(onGround() ? 0.3 : 0.9, 0.98, onGround() ? 0.3 : 0.9));
        if (level().isClientSide() && random.nextInt(50) == 0) {
            level().addParticle(
                ParticleTypes.MYCELIUM,
                getRandomX(0.8),
                getY() + 0.4 + random.nextFloat() * 0.5,
                getRandomZ(0.8),
                0,
                0.01,
                0
            );
        }
    }

    @Override
    public boolean isPickable() {
        return !isRemoved();
    }

    @Override
    public boolean isPushable() {
        return false;
    }

    @Override
    public boolean hurt(DamageSource source, float damage) {
        if (isRemoved() || !(source.getEntity() instanceof Player player) || !(level() instanceof ServerLevel level)) {
            return false;
        }
        level.sendParticles(
            new BlockParticleOption(ParticleTypes.BLOCK, Blocks.REDSTONE_BLOCK.defaultBlockState()),
            getX(),
            getY() + 0.25,
            getZ(),
            10,
            0.3,
            0.1,
            0.3,
            0.05
        );
        playSound(ModContent.GORE_BREAK.get(), 0.8F, 0.9F + random.nextFloat() * 0.2F);
        if (++hits >= 3 || player.isCreative()) {
            if (!player.isCreative()) {
                spawnAtLocation(new ItemStack(Items.BONE, 1 + random.nextInt(3)));
                spawnAtLocation(new ItemStack(Items.ROTTEN_FLESH, 1 + random.nextInt(3)));
            }
            discard();
        }
        return true;
    }

    @Override
    public InteractionResult interact(Player player, InteractionHand hand) {
        ItemStack held = player.getItemInHand(hand);
        if (!held.is(ItemTags.SHOVELS)) {
            return super.interact(player, hand);
        }
        if (level() instanceof ServerLevel level) {
            BlockState ground = level.getBlockState(BlockPos.containing(getX(), getY() - 0.2, getZ()));
            level.sendParticles(
                new BlockParticleOption(ParticleTypes.BLOCK, ground.isAir() ? Blocks.DIRT.defaultBlockState() : ground),
                getX(),
                getY() + 0.1,
                getZ(),
                50,
                0.45,
                0.1,
                0.45,
                0.05
            );
            level.playSound(null, blockPosition(), ModContent.BURY.get(), SoundSource.PLAYERS, 1.0F, 1.0F);
            if (hasCustomName()) {
                player.displayClientMessage(Component.translatable("message.wailmaw.buried", getCustomName()), true);
            }
            held.hurtAndBreak(1, player, LivingEntity.getSlotForHand(hand));
            discard();
        }
        return InteractionResult.SUCCESS;
    }

    @Override
    public AABB getBoundingBoxForCulling() {
        return getBoundingBox().inflate(1.5, 0.5, 1.5);
    }

    @Override
    protected void readAdditionalSaveData(CompoundTag in) {
        describe(
            in.contains("kind") ? in.getString("kind") : "wolf",
            in.getString("texture"),
            in.contains("collar") ? in.getInt("collar") : -1,
            in.contains("size") ? in.getFloat("size") : 1.0F
        );
    }

    @Override
    protected void addAdditionalSaveData(CompoundTag out) {
        out.putString("kind", kind());
        out.putString("texture", texture());
        out.putInt("collar", collar());
        out.putFloat("size", size());
    }
}
