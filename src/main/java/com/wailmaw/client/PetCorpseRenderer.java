package com.wailmaw.client;

import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.math.Axis;
import com.wailmaw.Wailmaw;
import com.wailmaw.client.rig.RigAssets;
import com.wailmaw.client.rig.RigModel;
import com.wailmaw.client.rig.RigPose;
import com.wailmaw.entity.PetCorpseEntity;
import java.util.HashMap;
import java.util.Map;
import net.minecraft.client.renderer.MultiBufferSource;
import net.minecraft.client.renderer.RenderType;
import net.minecraft.client.renderer.entity.EntityRenderer;
import net.minecraft.client.renderer.entity.EntityRendererProvider;
import net.minecraft.client.renderer.texture.OverlayTexture;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.item.DyeColor;
import org.joml.Matrix4f;

public class PetCorpseRenderer extends EntityRenderer<PetCorpseEntity> {

    private static final Map<String, ResourceLocation> COLLARS = Map.of(
        "wolf",
        ResourceLocation.withDefaultNamespace("textures/entity/wolf/wolf_collar.png"),
        "cat",
        ResourceLocation.withDefaultNamespace("textures/entity/cat/cat_collar.png")
    );
    private static final Map<String, String> FALLBACK = Map.of(
        "wolf",
        "minecraft:textures/entity/wolf/wolf_tame.png",
        "cat",
        "minecraft:textures/entity/cat/tabby.png",
        "parrot",
        "minecraft:textures/entity/parrot/parrot_red_blue.png",
        "horse",
        "minecraft:textures/entity/horse/horse_brown.png"
    );
    private final Map<RigModel, Matrix4f[]> still = new HashMap<>();
    private int generation = -1;

    public PetCorpseRenderer(EntityRendererProvider.Context context) {
        super(context);
        shadowRadius = 0.0F;
    }

    private static ResourceLocation own(String kind, String layer) {
        return Wailmaw.id("textures/entity/corpse_" + kind + layer + ".png");
    }

    @Override
    public ResourceLocation getTextureLocation(PetCorpseEntity e) {
        return own(e.kind(), "_gore");
    }

    private Matrix4f[] bones(RigModel m) {
        if (generation != RigAssets.INSTANCE.generation) {
            generation = RigAssets.INSTANCE.generation;
            still.clear();
        }
        return still.computeIfAbsent(m, k -> {
            RigPose p = new RigPose(k);
            Matrix4f[] out = new Matrix4f[k.size()];
            for (int i = 0; i < out.length; i++) {
                out[i] = new Matrix4f();
                p.bone(i, k.parent[i] < 0 ? null : out[k.parent[i]], out[i]);
            }
            return out;
        });
    }

    private void draw(
        RigModel m,
        PoseStack poseStack,
        MultiBufferSource buffers,
        RenderType type,
        int light,
        int color
    ) {
        m.render(poseStack.last(), buffers.getBuffer(type), bones(m), null, light, OverlayTexture.NO_OVERLAY, color);
    }

    @Override
    public void render(
        PetCorpseEntity e,
        float yaw,
        float pt,
        PoseStack poseStack,
        MultiBufferSource buffers,
        int light
    ) {
        String kind = e.kind(),
            coat = e.texture().isEmpty() ? FALLBACK.getOrDefault(kind, "") : e.texture();
        ResourceLocation texture = coat.isEmpty() ? null : ResourceLocation.tryParse(coat);
        RigModel fur = RigAssets.INSTANCE.model("corpse_" + kind),
            blood = RigAssets.INSTANCE.model("corpse_" + kind + "_blood"),
            gore = RigAssets.INSTANCE.model("corpse_" + kind + "_gore");
        poseStack.pushPose();
        poseStack.scale(e.size(), e.size(), e.size());
        poseStack.mulPose(Axis.YP.rotationDegrees(180 - e.getViewYRot(pt)));
        if (fur != null && texture != null) {
            draw(fur, poseStack, buffers, RenderType.entityCutoutNoCull(texture), light, -1);
            if (e.collar() >= 0 && COLLARS.containsKey(kind)) {
                draw(
                    fur,
                    poseStack,
                    buffers,
                    RenderType.entityCutoutNoCullZOffset(COLLARS.get(kind)),
                    light,
                    DyeColor.byId(e.collar()).getTextureDiffuseColor()
                );
            }
        }
        if (gore != null) {
            draw(gore, poseStack, buffers, RenderType.entityCutoutNoCull(own(kind, "_gore")), light, -1);
        }
        if (blood != null && texture != null) {
            // slightly above the coat, otherwise it flickers
            draw(blood, poseStack, buffers, RenderType.entityTranslucent(own(kind, "_blood")), light, -1);
        }
        poseStack.popPose();
        super.render(e, yaw, pt, poseStack, buffers, light);
    }
}
