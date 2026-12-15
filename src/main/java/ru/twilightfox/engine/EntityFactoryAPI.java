package ru.twilightfox.engine;

import net.kyori.adventure.text.Component;
import org.bukkit.Location;
import org.bukkit.attribute.Attribute;
import org.bukkit.entity.EntityType;
import org.bukkit.entity.LivingEntity;
import org.bukkit.event.EventHandler;
import org.bukkit.event.Listener;
import org.bukkit.event.entity.EntityDeathEvent;
import org.bukkit.plugin.Plugin;
import org.bukkit.scheduler.BukkitRunnable;

import java.util.Map;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.function.Consumer;

public class EntityFactoryAPI implements Listener {
    private final Plugin plugin;
    private final Map<UUID, CustomEntityHandle> active = new ConcurrentHashMap<>();

    public EntityFactoryAPI(Plugin plugin) {
        this.plugin = plugin;
    }

    public EntityBuilder create(String id, EntityType type) {
        return new EntityBuilder(id, type);
    }

    public int activeCount() { return active.size(); }

    public void cleanupAll() {
        active.values().forEach(h -> {
            if (h.rig != null) h.rig.destroy();
            if (h.entity != null && h.entity.isValid()) h.entity.remove();
        });
        active.clear();
    }

    @EventHandler
    public void onDeath(EntityDeathEvent e) {
        CustomEntityHandle h = active.remove(e.getEntity().getUniqueId());
        if (h != null) {
            if (h.rig != null) h.rig.destroy();
            if (h.onDeath != null) h.onDeath.accept(e);
        }
    }

    public class EntityBuilder {
        private final String id;
        private final EntityType type;
        private String title = "§cBoss";
        private double maxHp = 100.0;
        private double speed = 0.28;
        private boolean invisibleBase = false;
        private Consumer<ModelEngineAPI.RigInstance> rigSetup;
        private Consumer<CustomEntityHandle> aiTick;
        private Consumer<EntityDeathEvent> onDeath;

        public EntityBuilder(String id, EntityType type) {
            this.id = id;
            this.type = type;
        }

        public EntityBuilder name(String title) { this.title = title; return this; }
        public EntityBuilder hp(double hp) { this.maxHp = hp; return this; }
        public EntityBuilder speed(double speed) { this.speed = speed; return this; }
        public EntityBuilder model(boolean hideBase, Consumer<ModelEngineAPI.RigInstance> setup) {
            this.invisibleBase = hideBase;
            this.rigSetup = setup;
            return this;
        }
        public EntityBuilder ai(Consumer<CustomEntityHandle> tick) { this.aiTick = tick; return this; }
        public EntityBuilder onDeath(Consumer<EntityDeathEvent> handler) { this.onDeath = handler; return this; }

        public CustomEntityHandle spawn(Location loc) {
            LivingEntity ent = (LivingEntity) loc.getWorld().spawnEntity(loc, type);
            ent.customName(Component.text(title));
            ent.setCustomNameVisible(true);
            ent.setInvisible(invisibleBase);
            if (ent.getAttribute(Attribute.MAX_HEALTH) != null) {
                ent.getAttribute(Attribute.MAX_HEALTH).setBaseValue(maxHp);
                ent.setHealth(maxHp);
            }
            if (ent.getAttribute(Attribute.MOVEMENT_SPEED) != null) {
                ent.getAttribute(Attribute.MOVEMENT_SPEED).setBaseValue(speed);
            }
            ModelEngineAPI.RigInstance rig = null;
            if (rigSetup != null) {
                rig = Engine.models().spawn(loc);
                rigSetup.accept(rig);
            }
            CustomEntityHandle handle = new CustomEntityHandle(id, ent, rig, onDeath);
            active.put(ent.getUniqueId(), handle);
            startSyncLoop(handle, aiTick);
            return handle;
        }
    }

    private void startSyncLoop(CustomEntityHandle h, Consumer<CustomEntityHandle> aiTick) {
        new BukkitRunnable() {
            int tick = 0;
            @Override
            public void run() {
                if (!h.entity.isValid() || h.entity.isDead()) {
                    if (h.rig != null) h.rig.destroy();
                    active.remove(h.entity.getUniqueId());
                    cancel();
                    return;
                }
                if (h.rig != null) {
                    Location l = h.entity.getLocation();
                    h.rig.moveTo(l.getX(), l.getY(), l.getZ());
                }
                if (aiTick != null && tick % 2 == 0) aiTick.accept(h);
                tick++;
            }
        }.runTaskTimer(plugin, 1L, 1L);
    }

    public static class CustomEntityHandle {
        public final String id;
        public final LivingEntity entity;
        public final ModelEngineAPI.RigInstance rig;
        private final Consumer<EntityDeathEvent> onDeath;

        public CustomEntityHandle(String id, LivingEntity entity, ModelEngineAPI.RigInstance rig, Consumer<EntityDeathEvent> onDeath) {
            this.id = id;
            this.entity = entity;
            this.rig = rig;
            this.onDeath = onDeath;
        }
    }
}
