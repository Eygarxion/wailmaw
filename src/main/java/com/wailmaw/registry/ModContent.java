package com.wailmaw.registry;

import com.wailmaw.Wailmaw;
import com.wailmaw.block.BloodDecalBlock;
import com.wailmaw.block.GoreBlock;
import com.wailmaw.block.SkullTrophyBlock;
import com.wailmaw.entity.PetCorpseEntity;
import com.wailmaw.entity.WailmawEntity;
import com.wailmaw.item.MaulItem;
import java.util.ArrayList;
import java.util.List;
import java.util.function.Function;
import java.util.function.Supplier;
import net.minecraft.core.registries.Registries;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.ResourceKey;
import net.minecraft.sounds.SoundEvent;
import net.minecraft.tags.TagKey;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.MobCategory;
import net.minecraft.world.item.BlockItem;
import net.minecraft.world.item.CreativeModeTab;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Rarity;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.SoundType;
import net.minecraft.world.level.block.state.BlockBehaviour;
import net.minecraft.world.level.material.MapColor;
import net.minecraft.world.level.material.PushReaction;
import net.neoforged.bus.api.IEventBus;
import net.neoforged.neoforge.common.DeferredSpawnEggItem;
import net.neoforged.neoforge.common.util.DeferredSoundType;
import net.neoforged.neoforge.registries.DeferredRegister;

public final class ModContent {

    private static final DeferredRegister<SoundEvent> SOUNDS = DeferredRegister.create(
        Registries.SOUND_EVENT,
        Wailmaw.ID
    );
    private static final DeferredRegister<EntityType<?>> ENTITIES = DeferredRegister.create(
        Registries.ENTITY_TYPE,
        Wailmaw.ID
    );
    private static final DeferredRegister.Blocks BLOCKS = DeferredRegister.createBlocks(Wailmaw.ID);
    private static final DeferredRegister.Items ITEMS = DeferredRegister.createItems(Wailmaw.ID);
    private static final DeferredRegister<CreativeModeTab> TABS = DeferredRegister.create(
        Registries.CREATIVE_MODE_TAB,
        Wailmaw.ID
    );
    private static final List<Supplier<? extends Item>> TAB_ORDER = new ArrayList<>();

    // data/wailmaw/tags/block/smashable.json
    public static final TagKey<Block> SMASHABLE = TagKey.create(Registries.BLOCK, Wailmaw.id("smashable"));

    public static final Supplier<SoundEvent> HELP = sound("help"),
        WAIL = sound("wail"),
        SCREAM = sound("scream"),
        CHASE = sound("chase"),
        SNARL = sound("snarl"),
        IDLE = sound("idle"),
        SNIFF = sound("sniff"),
        HURT = sound("hurt"),
        DEATH = sound("death"),
        ATTACK = sound("attack"),
        BITE = sound("bite"),
        SMASH = sound("smash"),
        STUMBLE = sound("stumble"),
        DAWN = sound("dawn"),
        FEED = sound("feed"),
        PET_TAKEN = sound("pet_taken"),
        STEP_HEAVY = sound("step_heavy"),
        STEP_DRAG = sound("step_drag"),
        STEP_RUN = sound("step_run"),
        STEP_CLAW = sound("step_claw"),
        SWIM = sound("swim"),
        SPLASH = sound("splash"),
        WADE = sound("wade"),
        TEAR = sound("tear"),
        BURY = sound("bury"),
        GORE_PLACE = sound("gore_place"),
        GORE_BREAK = sound("gore_break"),
        BONE_PLACE = sound("bone_place"),
        BONE_BREAK = sound("bone_break"),
        SONG = sound("music_disc.do_not_answer");

    private static final SoundType FLESH = blockSounds(GORE_PLACE, GORE_BREAK);
    private static final SoundType BONES = blockSounds(BONE_PLACE, BONE_BREAK);

    public static final Supplier<EntityType<WailmawEntity>> WAILMAW = entity(
        "wailmaw",
        EntityType.Builder.of(WailmawEntity::new, MobCategory.MONSTER)
            .sized(0.92F, 2.8F)
            .eyeHeight(3.5F)
            .clientTrackingRange(10)
            .updateInterval(1)
    );
    public static final Supplier<EntityType<PetCorpseEntity>> PET_CORPSE = entity(
        "pet_corpse",
        EntityType.Builder.<PetCorpseEntity>of(PetCorpseEntity::new, MobCategory.MISC)
            .sized(1.1F, 0.45F)
            .clientTrackingRange(8)
            .updateInterval(10)
    );

    // white so the egg texture keeps its own colours
    public static final Supplier<Item> SPAWN_EGG = item("wailmaw_spawn_egg", p ->
        new DeferredSpawnEggItem(WAILMAW, 0xFFFFFF, 0xFFFFFF, p)
    );
    public static final Supplier<BloodDecalBlock> BLOOD_STAIN = decal("blood_stain"),
        BLOOD_POOL = decal("blood_pool"),
        BLOOD_SMEAR = decal("blood_smear"),
        BLOODY_HANDPRINT = decal("bloody_handprint"),
        CLAW_MARKS = decal("claw_marks");
    public static final Supplier<GoreBlock> GORE_PILE = block("gore_pile", p -> new GoreBlock(p, 6), remains()),
        BONE_PILE = block("bone_pile", p -> new GoreBlock(p, 5), remains().sound(BONES).mapColor(MapColor.SAND)),
        TORN_RIBCAGE = block("torn_ribcage", p -> new GoreBlock(p, 11), remains().sound(BONES).mapColor(MapColor.SAND));
    public static final Supplier<SkullTrophyBlock> WAILMAW_SKULL = block(
        "wailmaw_skull",
        SkullTrophyBlock::new,
        gore().sound(BONES).mapColor(MapColor.SAND).strength(1.0F)
    );

    public static final Supplier<Item> WAILMAW_MAUL = item("wailmaw_maul", MaulItem::new);
    // data/wailmaw/jukebox_song/do_not_answer.json
    public static final Supplier<Item> MUSIC_DISC = item("music_disc_do_not_answer", p ->
        new Item(
            p
                .stacksTo(1)
                .rarity(Rarity.RARE)
                .jukeboxPlayable(ResourceKey.create(Registries.JUKEBOX_SONG, Wailmaw.id("do_not_answer")))
        )
    );

    public static final Supplier<CreativeModeTab> TAB = TABS.register("wailmaw", () ->
        CreativeModeTab.builder()
            .title(Component.translatable("itemGroup.wailmaw"))
            .icon(() -> new ItemStack(WAILMAW_SKULL.get()))
            .displayItems((params, out) -> TAB_ORDER.forEach(i -> out.accept(i.get())))
            .build()
    );

    private ModContent() {}

    public static void register(IEventBus bus) {
        SOUNDS.register(bus);
        ENTITIES.register(bus);
        BLOCKS.register(bus);
        ITEMS.register(bus);
        TABS.register(bus);
    }

    private static Supplier<SoundEvent> sound(String name) {
        return SOUNDS.register(name, () -> SoundEvent.createVariableRangeEvent(Wailmaw.id(name)));
    }

    private static SoundType blockSounds(Supplier<SoundEvent> place, Supplier<SoundEvent> destroy) {
        // the game plays block sounds at 0.8 of their pitch
        return new DeferredSoundType(1.0F, 1.25F, destroy, place, place, place, place);
    }

    private static <T extends Entity> Supplier<EntityType<T>> entity(String name, EntityType.Builder<T> builder) {
        return ENTITIES.register(name, () -> builder.build(Wailmaw.ID + ":" + name));
    }

    private static Supplier<Item> item(String name, Function<Item.Properties, Item> factory) {
        Supplier<Item> i = ITEMS.register(name, () -> factory.apply(new Item.Properties()));
        TAB_ORDER.add(i);
        return i;
    }

    private static <B extends Block> Supplier<B> block(
        String name,
        Function<BlockBehaviour.Properties, B> factory,
        BlockBehaviour.Properties props
    ) {
        Supplier<B> b = BLOCKS.register(name, () -> factory.apply(props));
        TAB_ORDER.add(ITEMS.register(name, () -> new BlockItem(b.get(), new Item.Properties())));
        return b;
    }

    private static Supplier<BloodDecalBlock> decal(String name) {
        return block(name, BloodDecalBlock::new, stain());
    }

    private static BlockBehaviour.Properties stain() {
        return BlockBehaviour.Properties.of()
            .mapColor(MapColor.COLOR_RED)
            .replaceable()
            .noCollission()
            .strength(0.15F)
            .sound(FLESH)
            .noOcclusion()
            .noLootTable()
            .pushReaction(PushReaction.DESTROY);
    }

    private static BlockBehaviour.Properties remains() {
        return gore().noLootTable();
    }

    private static BlockBehaviour.Properties gore() {
        return BlockBehaviour.Properties.of()
            .mapColor(MapColor.COLOR_RED)
            .noCollission()
            .noOcclusion()
            .strength(0.4F)
            .sound(FLESH)
            .pushReaction(PushReaction.DESTROY);
    }
}
