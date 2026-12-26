package com.wailmaw;

import com.wailmaw.client.WailmawClient;
import com.wailmaw.entity.WailmawEntity;
import com.wailmaw.registry.ModContent;
import com.wailmaw.world.NightDirector;
import com.wailmaw.world.WailmawCommand;
import net.minecraft.resources.ResourceLocation;
import net.neoforged.api.distmarker.Dist;
import net.neoforged.bus.api.IEventBus;
import net.neoforged.fml.ModContainer;
import net.neoforged.fml.common.Mod;
import net.neoforged.fml.config.ModConfig;
import net.neoforged.neoforge.common.NeoForge;
import net.neoforged.neoforge.event.RegisterCommandsEvent;
import net.neoforged.neoforge.event.entity.EntityAttributeCreationEvent;

@Mod(Wailmaw.ID)
public final class Wailmaw {

    public static final String ID = "wailmaw";

    public Wailmaw(IEventBus bus, ModContainer container, Dist side) {
        ModContent.register(bus);
        container.registerConfig(ModConfig.Type.COMMON, WailmawConfig.SPEC);
        bus.addListener((EntityAttributeCreationEvent e) ->
            e.put(ModContent.WAILMAW.get(), WailmawEntity.createAttributes().build())
        );
        NeoForge.EVENT_BUS.addListener((RegisterCommandsEvent e) -> WailmawCommand.register(e.getDispatcher()));
        NightDirector.init();
        if (side == Dist.CLIENT) {
            WailmawClient.init(bus, container);
        }
    }

    public static ResourceLocation id(String path) {
        return ResourceLocation.fromNamespaceAndPath(ID, path);
    }
}
