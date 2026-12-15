package ru.twilightfox.engine;

import org.bukkit.Bukkit;
import org.bukkit.Location;
import org.bukkit.Material;
import org.bukkit.entity.Display;
import org.bukkit.entity.ItemDisplay;
import org.bukkit.inventory.ItemStack;
import org.bukkit.inventory.meta.ItemMeta;
import org.bukkit.plugin.Plugin;
import org.bukkit.scheduler.BukkitRunnable;
import org.bukkit.util.Transformation;
import org.joml.Quaternionf;
import org.joml.Vector3f;

import java.util.Map;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;

public class ModelEngineAPI {
    private final Plugin plugin;
    private final Map<UUID, RigInstance> rigs = new ConcurrentHashMap<>();

    public ModelEngineAPI(Plugin plugin) {
        this.plugin = plugin;
    }

    public RigInstance spawn(Location origin) {
        RigInstance rig = new RigInstance(origin.clone());
        rigs.put(rig.id, rig);
        return rig;
    }

    public RigInstance spawnDemoRig(Location origin) {
        RigInstance rig = spawn(origin);
        rig.addBone("core", Material.NETHER_STAR, 0, new Vector3f(0, 0, 0), new Vector3f(0.8f));
        rig.addBone("blade", Material.DIAMOND_SWORD, 0, new Vector3f(0.7f, 0.2f, 0), new Vector3f(1.2f));
        rig.bezierMove("blade", new Vector3f(0.7f, 0.2f, 0), new Vector3f(0, 1.4f, 0.5f), new Vector3f(-0.7f, 0.1f, 0.8f), 20);
        return rig;
    }

    public int activeCount() { return rigs.size(); }

    public void cleanupAll() {
        rigs.values().forEach(RigInstance::destroy);
        rigs.clear();
    }

    public class RigInstance {
        public final UUID id = UUID.randomUUID();
        private Location origin;
        private final Map<String, ItemDisplay> bones = new ConcurrentHashMap<>();

        public RigInstance(Location origin) { this.origin = origin; }

        public RigInstance addBone(String name, Material mat, int customModelData, Vector3f offset, Vector3f scale) {
            ItemStack item = new ItemStack(mat);
            if (customModelData > 0) {
                ItemMeta meta = item.getItemMeta();
                meta.setCustomModelData(customModelData);
                item.setItemMeta(meta);
            }
            ItemDisplay disp = origin.getWorld().spawn(origin, ItemDisplay.class, d -> {
                d.setItemStack(item);
                d.setBillboard(Display.Billboard.FIXED);
                d.setTransformation(new Transformation(offset, new Quaternionf(), scale, new Quaternionf()));
            });
            bones.put(name, disp);
            return this;
        }

        public RigInstance moveBone(String name, double x, double y, double z, float rx, float ry, float rz, int ticks) {
            ItemDisplay d = bones.get(name);
            if (d == null || !d.isValid()) return this;
            Transformation cur = d.getTransformation();
            Quaternionf rot = new Quaternionf().rotateXYZ((float) Math.toRadians(rx), (float) Math.toRadians(ry), (float) Math.toRadians(rz));
            d.setInterpolationDelay(0);
            d.setInterpolationDuration(Math.max(1, ticks));
            d.setTransformation(new Transformation(new Vector3f((float) x, (float) y, (float) z), rot, cur.getScale(), new Quaternionf()));
            return this;
        }

        public RigInstance moveTo(double x, double y, double z) {
            this.origin = new Location(origin.getWorld(), x, y, z, origin.getYaw(), origin.getPitch());
            bones.values().forEach(d -> { if (d.isValid()) d.teleport(this.origin); });
            return this;
        }

        public void bezierMove(String bone, Vector3f p0, Vector3f p1, Vector3f p2, int steps) {
            new BukkitRunnable() {
                int step = 0;
                @Override
                public void run() {
                    if (step > steps || !bones.containsKey(bone)) { cancel(); return; }
                    float t = (float) step / steps;
                    float u = 1f - t;
                    float x = u * u * p0.x + 2 * u * t * p1.x + t * t * p2.x;
                    float y = u * u * p0.y + 2 * u * t * p1.y + t * t * p2.y;
                    float z = u * u * p0.z + 2 * u * t * p1.z + t * t * p2.z;
                    moveBone(bone, x, y, z, t * 360f, 0f, 0f, 1);
                    step++;
                }
            }.runTaskTimer(plugin, 0L, 1L);
        }

        public void destroy() {
            bones.values().forEach(d -> { if (d.isValid()) d.remove(); });
            bones.clear();
            rigs.remove(id);
        }
    }
}
