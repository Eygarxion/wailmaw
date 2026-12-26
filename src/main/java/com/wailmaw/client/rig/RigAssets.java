package com.wailmaw.client.rig;

import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import com.mojang.logging.LogUtils;
import com.wailmaw.Wailmaw;
import java.io.IOException;
import java.io.Reader;
import java.util.HashMap;
import java.util.Map;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.packs.resources.ResourceManager;
import net.minecraft.server.packs.resources.ResourceManagerReloadListener;
import org.slf4j.Logger;

// F3+T reloads these
public final class RigAssets implements ResourceManagerReloadListener {

    public static final RigAssets INSTANCE = new RigAssets();
    private static final Logger LOG = LogUtils.getLogger();
    private final Map<String, RigModel> models = new HashMap<>();
    private final Map<String, RigClip> clips = new HashMap<>();
    public int generation;

    private RigAssets() {}

    @Override
    public void onResourceManagerReload(ResourceManager manager) {
        models.clear();
        clips.clear();
        generation++;
        manager
            .listResources(
                "wailmaw/geo",
                id -> id.getNamespace().equals(Wailmaw.ID) && id.getPath().endsWith(".geo.json")
            )
            .forEach((id, res) -> {
                try (Reader r = res.openAsReader()) {
                    String key = id
                        .getPath()
                        .substring("wailmaw/geo/".length(), id.getPath().length() - ".geo.json".length());
                    models.put(key, RigModel.parse(JsonParser.parseReader(r).getAsJsonObject()));
                } catch (IOException | RuntimeException e) {
                    LOG.error("Could not read model {}", id, e);
                }
            });
        RigModel body = models.get("wailmaw");
        if (body != null) {
            ResourceLocation file = Wailmaw.id("wailmaw/animations/wailmaw.animation.json");
            manager.getResource(file).ifPresent(res -> {
                try (Reader r = res.openAsReader()) {
                    JsonObject all = JsonParser.parseReader(r).getAsJsonObject().getAsJsonObject("animations");
                    for (Map.Entry<String, JsonElement> e : all.entrySet()) {
                        String key = e.getKey().substring(e.getKey().lastIndexOf('.') + 1);
                        clips.put(key, new RigClip(key, e.getValue().getAsJsonObject(), body));
                    }
                } catch (IOException | RuntimeException e) {
                    LOG.error("Could not read animations {}", file, e);
                }
            });
        }
        LOG.info(
            "Wailmaw: {} models ({} faces in the creature), {} animations",
            models.size(),
            body == null ? 0 : body.quadCount,
            clips.size()
        );
    }

    public RigModel model(String key) {
        return models.get(key);
    }

    public RigClip clip(String key) {
        return clips.get(key);
    }
}
