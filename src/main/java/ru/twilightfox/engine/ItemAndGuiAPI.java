package ru.twilightfox.engine;

import net.kyori.adventure.text.Component;
import org.bukkit.Bukkit;
import org.bukkit.Material;
import org.bukkit.NamespacedKey;
import org.bukkit.entity.Player;
import org.bukkit.event.EventHandler;
import org.bukkit.event.Listener;
import org.bukkit.event.entity.EntityDamageByEntityEvent;
import org.bukkit.event.inventory.InventoryClickEvent;
import org.bukkit.event.inventory.InventoryCloseEvent;
import org.bukkit.event.player.PlayerInteractEvent;
import org.bukkit.inventory.Inventory;
import org.bukkit.inventory.ItemStack;
import org.bukkit.inventory.meta.ItemMeta;
import org.bukkit.persistence.PersistentDataType;
import org.bukkit.plugin.Plugin;

import java.util.*;
import java.util.concurrent.ConcurrentHashMap;
import java.util.function.BiConsumer;
import java.util.function.Consumer;

public class ItemAndGuiAPI implements Listener {
    private final NamespacedKey itemKey;
    private final Map<String, ItemSpec> items = new ConcurrentHashMap<>();
    private final Map<UUID, GuiMenu> openMenus = new ConcurrentHashMap<>();

    public ItemAndGuiAPI(Plugin plugin) {
        this.itemKey = new NamespacedKey(plugin, "tengine_item_id");
    }

    public ItemBuilder registerItem(String id, Material mat) {
        return new ItemBuilder(id, mat);
    }

    public ItemStack createStack(String id) {
        ItemSpec spec = items.get(id);
        return spec != null ? spec.stack.clone() : new ItemStack(Material.AIR);
    }

    public GuiMenu menu(String title, int rows) {
        return new GuiMenu(title, Math.max(1, Math.min(6, rows)) * 9);
    }

    @EventHandler
    public void onInteract(PlayerInteractEvent e) {
        String id = getItemId(e.getItem());
        if (id != null && items.containsKey(id) && items.get(id).onUse != null) {
            items.get(id).onUse.accept(e.getPlayer());
            e.setCancelled(true);
        }
    }

    @EventHandler
    public void onHit(EntityDamageByEntityEvent e) {
        if (e.getDamager() instanceof Player p) {
            String id = getItemId(p.getInventory().getItemInMainHand());
            if (id != null && items.containsKey(id) && items.get(id).onHit != null) {
                items.get(id).onHit.accept(p, e);
            }
        }
    }

    @EventHandler
    public void onMenuClick(InventoryClickEvent e) {
        if (!(e.getWhoClicked() instanceof Player p)) return;
        GuiMenu m = openMenus.get(p.getUniqueId());
        if (m != null && e.getView().getTopInventory().equals(m.inv)) {
            e.setCancelled(true);
            Consumer<Player> act = m.actions.get(e.getRawSlot());
            if (act != null) act.accept(p);
        }
    }

    @EventHandler
    public void onMenuClose(InventoryCloseEvent e) {
        openMenus.remove(e.getPlayer().getUniqueId());
    }

    private String getItemId(ItemStack stack) {
        if (stack == null || !stack.hasItemMeta()) return null;
        return stack.getItemMeta().getPersistentDataContainer().get(itemKey, PersistentDataType.STRING);
    }

    public class ItemBuilder {
        private final String id;
        private final ItemStack stack;
        private Consumer<Player> onUse;
        private BiConsumer<Player, EntityDamageByEntityEvent> onHit;

        public ItemBuilder(String id, Material mat) {
            this.id = id;
            this.stack = new ItemStack(mat);
            ItemMeta meta = stack.getItemMeta();
            meta.getPersistentDataContainer().set(itemKey, PersistentDataType.STRING, id);
            stack.setItemMeta(meta);
        }

        public ItemBuilder name(String name) {
            ItemMeta m = stack.getItemMeta();
            m.displayName(Component.text(name));
            stack.setItemMeta(m);
            return this;
        }

        public ItemBuilder modelData(int cmd) {
            ItemMeta m = stack.getItemMeta();
            m.setCustomModelData(cmd);
            stack.setItemMeta(m);
            return this;
        }

        public ItemBuilder onUse(Consumer<Player> fn) { this.onUse = fn; return this; }
        public ItemBuilder onHit(BiConsumer<Player, EntityDamageByEntityEvent> fn) { this.onHit = fn; return this; }

        public ItemStack build() {
            items.put(id, new ItemSpec(stack.clone(), onUse, onHit));
            return stack.clone();
        }
    }

    public class GuiMenu {
        private final Inventory inv;
        private final Map<Integer, Consumer<Player>> actions = new HashMap<>();

        public GuiMenu(String title, int size) {
            this.inv = Bukkit.createInventory(null, size, Component.text(title));
        }

        public GuiMenu button(int slot, Material mat, String label, Consumer<Player> onClick) {
            ItemStack it = new ItemStack(mat);
            ItemMeta m = it.getItemMeta();
            m.displayName(Component.text(label));
            it.setItemMeta(m);
            inv.setItem(slot, it);
            if (onClick != null) actions.put(slot, onClick);
            return this;
        }

        public void open(Player p) {
            openMenus.put(p.getUniqueId(), this);
            p.openInventory(inv);
        }
    }

    private record ItemSpec(ItemStack stack, Consumer<Player> onUse, BiConsumer<Player, EntityDamageByEntityEvent> onHit) {}
}
