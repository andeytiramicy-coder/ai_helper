package ru.twilightfox.engine;

import org.bukkit.Location;
import org.bukkit.Material;
import org.bukkit.Particle;
import org.bukkit.World;
import org.bukkit.entity.Player;
import org.bukkit.plugin.Plugin;
import org.bukkit.scheduler.BukkitRunnable;

import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.function.Consumer;

public class WorldBuilderAPI {
    private final Plugin plugin;
    private final Map<String, TriggerZone> zones = new ConcurrentHashMap<>();

    public WorldBuilderAPI(Plugin plugin) {
        this.plugin = plugin;
        startZoneTicker();
    }

    public WorldBuilderAPI buildArena(Location center, int radius) {
        World w = center.getWorld();
        int cx = center.getBlockX(), cy = center.getBlockY() - 1, cz = center.getBlockZ();
        int r2 = radius * radius;
        for (int dx = -radius; dx <= radius; dx++) {
            for (int dz = -radius; dz <= radius; dz++) {
                int d2 = dx * dx + dz * dz;
                if (d2 <= r2) {
                    Material floor = (d2 >= (radius - 1) * (radius - 1)) ? Material.CHISELED_STONE_BRICKS : Material.POLISHED_DEEPSLATE;
                    w.getBlockAt(cx + dx, cy, cz + dz).setType(floor);
                    for (int dy = 1; dy <= 5; dy++) {
                        w.getBlockAt(cx + dx, cy + dy, cz + dz).setType(Material.AIR);
                    }
                    if (d2 >= (radius - 1) * (radius - 1)) {
                        w.getBlockAt(cx + dx, cy + 1, cz + dz).setType(Material.STONE_BRICK_WALL);
                    }
                }
            }
        }
        return this;
    }

    public WorldBuilderAPI platform(Location center, int halfSize, Material mat) {
        World w = center.getWorld();
        int cx = center.getBlockX(), cy = center.getBlockY(), cz = center.getBlockZ();
        for (int dx = -halfSize; dx <= halfSize; dx++) {
            for (int dz = -halfSize; dz <= halfSize; dz++) {
                w.getBlockAt(cx + dx, cy, cz + dz).setType(mat);
            }
        }
        return this;
    }

    public WorldBuilderAPI ringParticles(Location center, double radius, Particle particle, int points) {
        for (int i = 0; i < points; i++) {
            double angle = 2 * Math.PI * i / points;
            double x = center.getX() + Math.cos(angle) * radius;
            double z = center.getZ() + Math.sin(angle) * radius;
            center.getWorld().spawnParticle(particle, x, center.getY(), z, 1, 0, 0, 0, 0);
        }
        return this;
    }

    public WorldBuilderAPI registerZone(String id, Location center, double radius, Consumer<Player> onEnter) {
        zones.put(id, new TriggerZone(center.clone(), radius * radius, onEnter));
        return this;
    }

    private void startZoneTicker() {
        new BukkitRunnable() {
            @Override
            public void run() {
                if (zones.isEmpty()) return;
                for (TriggerZone z : zones.values()) {
                    for (Player p : z.center.getWorld().getPlayers()) {
                        if (p.getLocation().distanceSquared(z.center) <= z.radiusSq) {
                            z.onEnter.accept(p);
                        }
                    }
                }
            }
        }.runTaskTimer(plugin, 10L, 10L);
    }

    private record TriggerZone(Location center, double radiusSq, Consumer<Player> onEnter) {}
}
