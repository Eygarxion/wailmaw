package com.wailmaw.client;

import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.math.Axis;
import com.wailmaw.Wailmaw;
import com.wailmaw.client.rig.RigModel;
import com.wailmaw.entity.WailmawEntity;
import net.minecraft.client.renderer.LightTexture;
import net.minecraft.client.renderer.MultiBufferSource;
import net.minecraft.client.renderer.RenderType;
import net.minecraft.client.renderer.culling.Frustum;
import net.minecraft.client.renderer.entity.EntityRenderer;
import net.minecraft.client.renderer.entity.EntityRendererProvider;
import net.minecraft.client.renderer.texture.OverlayTexture;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.util.Mth;
import org.joml.Matrix4f;

public class WailmawRenderer extends EntityRenderer<WailmawEntity> {

    private static final ResourceLocation TEXTURE = Wailmaw.id("textures/entity/wailmaw.png");
    private static final ResourceLocation GLOW = Wailmaw.id("textures/entity/wailmaw_glow.png");
    private Matrix4f[] bones = new Matrix4f[0];
    private boolean[] body, eyes;
    private RigModel preparedFor;

    public WailmawRenderer(EntityRendererProvider.Context context) {
        super(context);
        shadowRadius = 0.95F;
    }

    @Override
    public ResourceLocation getTextureLocation(WailmawEntity mob) {
        return TEXTURE;
    }

    // noCulling is on because of the step sounds, so check the frustum here
    @Override
    public boolean shouldRender(WailmawEntity mob, Frustum view, double x, double y, double z) {
        return mob.shouldRender(x, y, z) && view.isVisible(mob.getBoundingBoxForCulling());
    }

    private void prepare(RigModel m) {
        if (preparedFor != m) {
            preparedFor = m;
            eyes = m.subtree("eye_L", "eye_R");
            body = new boolean[m.size()];
            bones = new Matrix4f[m.size()];
            for (int i = 0; i < bones.length; i++) {
                body[i] = !eyes[i];
                bones[i] = new Matrix4f();
            }
        }
    }

    @Override
    public void render(
        WailmawEntity mob,
        float yaw,
        float pt,
        PoseStack poseStack,
        MultiBufferSource buffers,
        int light
    ) {
        if (mob.clientBrain() instanceof WailmawAnimator animator && animator.model() != null && !mob.isInvisible()) {
            RigModel m = animator.model();
            prepare(m);
            float bodyYaw = Mth.rotLerp(pt, mob.yBodyRotO, mob.yBodyRot);
            float scale = mob.getScale();
            if (animator.evaluate(pt, bodyYaw, bones)) {
                int overlay = OverlayTexture.pack(
                    OverlayTexture.u(0),
                    OverlayTexture.v(mob.hurtTime > 0 && mob.deathTime == 0)
                );
                poseStack.pushPose();
                poseStack.scale(scale, scale, scale);
                poseStack.mulPose(Axis.YP.rotationDegrees(180 - bodyYaw));
                m.render(
                    poseStack.last(),
                    buffers.getBuffer(RenderType.entityCutoutNoCull(TEXTURE)),
                    bones,
                    body,
                    light,
                    overlay,
                    -1
                );
                m.render(
                    poseStack.last(),
                    buffers.getBuffer(RenderType.eyes(GLOW)),
                    bones,
                    eyes,
                    LightTexture.FULL_BRIGHT,
                    OverlayTexture.NO_OVERLAY,
                    -1
                );
                poseStack.popPose();
            }
        }
        super.render(mob, yaw, pt, poseStack, buffers, light);
    }
}
