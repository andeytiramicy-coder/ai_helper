package ru.twilightfox.engine;

import org.bukkit.Location;
import org.bukkit.Particle;
import org.bukkit.block.BlockFace;
import org.bukkit.entity.Entity;
import org.bukkit.entity.LivingEntity;
import org.bukkit.entity.Player;
import org.bukkit.event.EventHandler;
import org.bukkit.event.Listener;
import org.bukkit.event.entity.EntityDamageEvent;
import org.bukkit.event.player.PlayerMoveEvent;
import org.bukkit.plugin.Plugin;
import org.bukkit.util.RayTraceResult;
import org.bukkit.util.Vector;

import java.util.*;
import java.util.concurrent.ConcurrentHashMap;

public class PhysicsActionAPI implements Listener {
    private final Plugin plugin;
    private final Map<UUID, Long> iFramesUntil = new ConcurrentHashMap<>();
    private final Set<UUID> wallRunEnabled = ConcurrentHashMap.newKeySet();

    public PhysicsActionAPI(Plugin plugin) {
        this.plugin = plugin;
    }

    public PhysicsActionAPI dash(LivingEntity entity, double power, double liftY, int invulnerableTicks) {
        Vector dir = entity.getLocation().getDirection().setY(0).normalize().multiply(power).setY(liftY);
        entity.setVelocity(dir);
        entity.getWorld().spawnParticle(Particle.CLOUD, entity.getLocation(), 12, 0.3, 0.1, 0.3, 0.05);
        if (invulnerableTicks > 0) {
            iFramesUntil.put(entity.getUniqueId(), System.currentTimeMillis() + invulnerableTicks * 50L);
        }
        return this;
    }

    public PhysicsActionAPI knockback(LivingEntity target, Location source, double force, double upY) {
        Vector push = target.getLocation().toVector().subtract(source.toVector()).setY(0).normalize().multiply(force).setY(upY);
        target.setVelocity(push);
        return this;
    }

    public PhysicsActionAPI pullTo(Entity entity, Location target, double speed) {
        Vector pull = target.toVector().subtract(entity.getLocation().toVector()).normalize().multiply(speed);
        entity.setVelocity(pull);
        return this;
    }

    public List<LivingEntity> hitSphere(Location center, double radius, double damage, LivingEntity attacker) {
        List<LivingEntity> hit = new ArrayList<>();
        for (Entity e : center.getWorld().getNearbyEntities(center, radius, radius, radius)) {
            if (e instanceof LivingEntity le && !e.equals(attacker)) {
                le.damage(damage, attacker);
                hit.add(le);
            }
        }
        return hit;
    }

    public LivingEntity rayTraceTarget(LivingEntity source, double range, double raySize) {
        Location eye = source.getEyeLocation();
        RayTraceResult res = source.getWorld().rayTraceEntities(eye, eye.getDirection(), range, raySize, e -> e instanceof LivingEntity && !e.equals(source));
        return (res != null && res.getHitEntity() instanceof LivingEntity le) ? le : null;
    }

    public PhysicsActionAPI wallRun(Player player, boolean enabled) {
        if (enabled) wallRunEnabled.add(player.getUniqueId());
        else wallRunEnabled.remove(player.getUniqueId());
        return this;
    }

    @EventHandler
    public void onDamage(EntityDamageEvent e) {
        Long until = iFramesUntil.get(e.getEntity().getUniqueId());
        if (until != null && System.currentTimeMillis() < until) {
            e.setCancelled(true);
        }
    }

    @EventHandler
    public void onMove(PlayerMoveEvent e) {
        Player p = e.getPlayer();
        if (!wallRunEnabled.contains(p.getUniqueId()) || !p.isSprinting() || p.isOnGround()) return;
        Location loc = p.getLocation();
        boolean nearWall = false;
        for (BlockFace face : new BlockFace[]{BlockFace.NORTH, BlockFace.SOUTH, BlockFace.EAST, BlockFace.WEST}) {
            if (loc.getBlock().getRelative(face).getType().isSolid()) { nearWall = true; break; }
        }
        if (nearWall && p.getVelocity().getY() < 0.05) {
            Vector v = p.getLocation().getDirection().setY(0).normalize().multiply(0.55).setY(0.04);
            p.setVelocity(v);
        }
    }
}
