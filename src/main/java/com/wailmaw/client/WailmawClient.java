package com.wailmaw.client;

import com.wailmaw.WailmawConfig;
import com.wailmaw.client.rig.RigAssets;
import com.wailmaw.entity.WailmawEntity;
import com.wailmaw.registry.ModContent;
import net.minecraft.client.Minecraft;
import net.minecraft.util.Mth;
import net.minecraft.world.phys.Vec3;
import net.neoforged.bus.api.IEventBus;
import net.neoforged.fml.ModContainer;
import net.neoforged.neoforge.client.event.ClientTickEvent;
import net.neoforged.neoforge.client.event.EntityRenderersEvent;
import net.neoforged.neoforge.client.event.RegisterClientReloadListenersEvent;
import net.neoforged.neoforge.client.event.ViewportEvent;
import net.neoforged.neoforge.client.gui.ConfigurationScreen;
import net.neoforged.neoforge.client.gui.IConfigScreenFactory;
import net.neoforged.neoforge.common.NeoForge;

public final class WailmawClient {

    private static float shake;
    private static float prevShake;
    private static float fadePerTick;
    private static int time;

    private WailmawClient() {}

    public static void init(IEventBus bus, ModContainer container) {
        WailmawEntity.clientBrain = WailmawAnimator::new;
        container.registerExtensionPoint(IConfigScreenFactory.class, ConfigurationScreen::new);
        bus.addListener((RegisterClientReloadListenersEvent e) -> e.registerReloadListener(RigAssets.INSTANCE));
        bus.addListener((EntityRenderersEvent.RegisterRenderers e) -> {
            e.registerEntityRenderer(ModContent.WAILMAW.get(), WailmawRenderer::new);
            e.registerEntityRenderer(ModContent.PET_CORPSE.get(), PetCorpseRenderer::new);
        });
        NeoForge.EVENT_BUS.addListener((ClientTickEvent.Post e) -> {
            if (!Minecraft.getInstance().isPaused()) {
                prevShake = shake;
                shake = Math.max(0, shake - fadePerTick);
                time++;
            }
        });
        NeoForge.EVENT_BUS.addListener((ViewportEvent.ComputeCameraAngles e) -> {
            float pt = (float) e.getPartialTick();
            float s = Mth.lerp(pt, prevShake, shake);
            if (s > 0.001F && WailmawConfig.CAMERA_SHAKE.get()) {
                float t = time + pt;
                e.setPitch(e.getPitch() + s * (Mth.sin(t * 2.9F) * 0.55F + Mth.sin(t * 5.3F + 1) * 0.3F));
                e.setYaw(e.getYaw() + s * (Mth.sin(t * 2.3F + 2) * 0.35F + Mth.sin(t * 6.1F) * 0.2F));
                e.setRoll(e.getRoll() + s * Mth.sin(t * 3.7F + 4) * 0.45F);
            }
        });
    }

    public static void shake(Vec3 from, float strength, float reach, int ticks) {
        var player = Minecraft.getInstance().player;
        if (player == null) {
            return;
        }
        float d = (float) player.position().distanceTo(from);
        float s = strength * Math.clamp(1 - d / reach, 0, 1);
        if (s > shake) {
            shake = s;
            fadePerTick = s / ticks;
        }
    }
}
