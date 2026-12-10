package ru.twilightfox.brewery;

import net.kyori.adventure.text.serializer.legacy.LegacyComponentSerializer;
import org.bukkit.*;
import org.bukkit.block.Block;
import org.bukkit.block.BlockFace;
import org.bukkit.entity.*;
import org.bukkit.event.*;
import org.bukkit.event.block.*;
import org.bukkit.event.entity.ItemSpawnEvent;
import org.bukkit.event.player.PlayerInteractEvent;
import org.bukkit.inventory.*;
import org.bukkit.scheduler.BukkitRunnable;
import org.bukkit.util.Transformation;
import org.joml.AxisAngle4f;
import org.joml.Vector3f;
import java.util.*;

public final class CauldronStirManager implements Listener {

    private final TwilightBreweryPlugin plugin;
    private final Map<String, CauldronState> activeCauldrons = new HashMap<>();
    private static final Set<Material> HEAT = Set.of(
            Material.FIRE, Material.SOUL_FIRE, Material.CAMPFIRE,
            Material.SOUL_CAMPFIRE, Material.LAVA, Material.MAGMA_BLOCK
    );

    public CauldronStirManager(TwilightBreweryPlugin plugin) {
        this.plugin = plugin;
        startTimerLoop();
    }

    private void startTimerLoop() {
        new BukkitRunnable() {
            @Override
            public void run() {
                var it = activeCauldrons.entrySet().iterator();
                while (it.hasNext()) {
                    CauldronState st = it.next().getValue();
                    Block b = st.loc.getBlock();
                    if (b.getType() != Material.WATER_CAULDRON) {
                        removeHolo(st);
                        it.remove();
                        continue;
                    }
                    boolean hot = isHeated(b);
                    if (hot) st.seconds++;
                    updateHolo(st, hot);
                }
            }
        }.runTaskTimer(plugin, 20L, 20L);
    }

    @EventHandler(priority = EventPriority.MONITOR, ignoreCancelled = true)
    public void onIngredientDrop(ItemSpawnEvent e) {
        new BukkitRunnable() {
            int checks = 0;
            @Override
            public void run() {
                if (!e.getEntity().isValid() || checks++ > 15) { cancel(); return; }
                Block b = e.getEntity().getLocation().getBlock();
                if (b.getType() == Material.WATER_CAULDRON && isHeated(b)) {
                    getOrCreate(b);
                    cancel();
                }
            }
        }.runTaskTimer(plugin, 2L, 3L);
    }

    @EventHandler(priority = EventPriority.HIGH)
    public void onStir(PlayerInteractEvent e) {
        if (e.getHand() != EquipmentSlot.HAND || e.getAction() != Action.RIGHT_CLICK_BLOCK) return;
        Block b = e.getClickedBlock();
        if (b == null || b.getType() != Material.WATER_CAULDRON) return;
        if (e.getItem() == null || e.getItem().getType() != Material.STICK) return;

        e.setCancelled(true);
        Player p = e.getPlayer();
        CauldronState st = getOrCreate(b);
        if (st.stirring) { msg(p, "&8[&6TwilightFox&8] &eВарево уже перемешивается!"); return; }
        if (st.stirs >= 3) { msg(p, "&8[&6TwilightFox&8] &aИдеально перемешано (3/3)!"); return; }

        st.stirring = true;
        animateStick(p, b, st);
    }

    private void animateStick(Player p, Block b, CauldronState st) {
        Location center = b.getLocation().add(0.5, 0.75, 0.5);
        ItemDisplay stick = b.getWorld().spawn(center, ItemDisplay.class, d -> {
            d.setItemStack(new ItemStack(Material.STICK));
            d.setBillboard(Display.Billboard.FIXED);
            d.setPersistent(false);
        });

        new BukkitRunnable() {
            int tick = 0;
            @Override
            public void run() {
                if (tick >= 50 || !stick.isValid() || b.getType() != Material.WATER_CAULDRON) {
                    if (stick.isValid()) stick.remove();
                    st.stirring = false;
                    if (tick >= 50) {
                        st.stirs++;
                        b.getWorld().playSound(center, Sound.ENTITY_EXPERIENCE_ORB_PICKUP, 0.9f, 1.3f);
                        msg(p, "&8[&6TwilightFox&8] &aВы помешали варево &f(" + st.stirs + "/3)&a!");
                        updateHolo(st, isHeated(b));
                    }
                    cancel();
                    return;
                }
                double a = tick * 0.35;
                float ox = (float) (java.lang.Math.cos(a) * 0.16), oz = (float) (java.lang.Math.sin(a) * 0.16);
                stick.setTransformation(new Transformation(
                        new Vector3f(ox, 0.12f, oz), new AxisAngle4f((float) a, 0f, 1f, 0f),
                        new Vector3f(0.85f, 0.85f, 0.85f), new AxisAngle4f(0.6f, 1f, 0f, 0f)
                ));
                if (tick % 10 == 0) {
                    p.swingMainHand();
                    b.getWorld().playSound(center, Sound.ENTITY_GENERIC_SWIM, 0.5f, 1.2f);
                }
                Location pl = center.clone().add(ox * 1.4, 0.15, oz * 1.4);
                b.getWorld().spawnParticle(Particle.BUBBLE_POP, pl, 3, 0.05, 0.05, 0.05, 0.01);
                b.getWorld().spawnParticle(Particle.SPLASH, pl, 2, 0.05, 0.05, 0.05, 0.02);
                tick++;
            }
        }.runTaskTimer(plugin, 0L, 1L);
    }

    public int consumeStirBonus(Location loc) {
        if (loc == null) return 0;
        CauldronState st = activeCauldrons.remove(key(loc));
        if (st == null) return 0;
        removeHolo(st);
        return st.stirs >= 3 ? 2 : (st.stirs > 0 ? 1 : 0);
    }

    private CauldronState getOrCreate(Block b) {
        return activeCauldrons.computeIfAbsent(key(b.getLocation()), k -> {
            TextDisplay td = b.getWorld().spawn(b.getLocation().add(0.5, 1.45, 0.5), TextDisplay.class, d -> {
                d.setBillboard(Display.Billboard.CENTER);
                d.setBackgroundColor(Color.fromARGB(150, 15, 15, 25));
                d.setPersistent(false);
            });
            CauldronState st = new CauldronState(b.getLocation(), td);
            updateHolo(st, isHeated(b));
            return st;
        });
    }

    private void updateHolo(CauldronState st, boolean hot) {
        if (st.holo == null || !st.holo.isValid()) return;
        String t = String.format("%02d:%02d", st.seconds / 60, st.seconds % 60);
        String bar = "&a●".repeat(st.stirs) + "&8○".repeat(3 - st.stirs);
        String raw = (hot ? "&6🔥 Кипит" : "&7❄ Нет огня") + " &8| &e⏱ " + t + "\n&7Помешивание: " + bar + " &f(" + st.stirs + "/3)";
        st.holo.text(LegacyComponentSerializer.legacyAmpersand().deserialize(raw));
    }

    private boolean isHeated(Block b) { return HEAT.contains(b.getRelative(BlockFace.DOWN).getType()); }
    private void msg(Player p, String s) { p.sendMessage(LegacyComponentSerializer.legacyAmpersand().deserialize(s)); }
    private void removeHolo(CauldronState st) { if (st.holo != null && st.holo.isValid()) st.holo.remove(); }
    private String key(Location l) { return l.getWorld().getName() + ":" + l.getBlockX() + ":" + l.getBlockY() + ":" + l.getBlockZ(); }

    @EventHandler
    public void onBreak(BlockBreakEvent e) {
        CauldronState st = activeCauldrons.remove(key(e.getBlock().getLocation()));
        if (st != null) removeHolo(st);
    }

    public void cleanup() {
        activeCauldrons.values().forEach(this::removeHolo);
        activeCauldrons.clear();
    }

    private static final class CauldronState {
        final Location loc;
        final TextDisplay holo;
        int seconds, stirs;
        boolean stirring;
        CauldronState(Location loc, TextDisplay holo) { this.loc = loc; this.holo = holo; }
    }
}
