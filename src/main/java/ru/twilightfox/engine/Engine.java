package ru.twilightfox.engine;

import org.bukkit.Bukkit;
import org.bukkit.command.Command;
import org.bukkit.command.CommandSender;
import org.bukkit.entity.Player;
import org.bukkit.plugin.java.JavaPlugin;

public final class Engine extends JavaPlugin {
    private static Engine instance;
    private ModelEngineAPI modelApi;
    private EntityFactoryAPI entityApi;
    private PhysicsActionAPI physicsApi;
    private WorldBuilderAPI worldApi;
    private ItemAndGuiAPI itemAndGuiApi;

    @Override
    public void onEnable() {
        instance = this;
        this.modelApi = new ModelEngineAPI(this);
        this.entityApi = new EntityFactoryAPI(this);
        this.physicsApi = new PhysicsActionAPI(this);
        this.worldApi = new WorldBuilderAPI(this);
        this.itemAndGuiApi = new ItemAndGuiAPI(this);
        Bukkit.getPluginManager().registerEvents(this.physicsApi, this);
        Bukkit.getPluginManager().registerEvents(this.itemAndGuiApi, this);
        Bukkit.getPluginManager().registerEvents(this.entityApi, this);
        getLogger().info("TwilightCoreEngine SDK initialized (models, entities, physics, world, items, ui).");
    }

    @Override
    public void onDisable() {
        if (modelApi != null) modelApi.cleanupAll();
        if (entityApi != null) entityApi.cleanupAll();
        instance = null;
    }

    public static Engine get() {
        if (instance == null) {
            throw new IllegalStateException("TwilightCoreEngine is not enabled yet!");
        }
        return instance;
    }

    public static ModelEngineAPI models() { return get().modelApi; }
    public static EntityFactoryAPI entities() { return get().entityApi; }
    public static PhysicsActionAPI physics() { return get().physicsApi; }
    public static WorldBuilderAPI world() { return get().worldApi; }
    public static ItemAndGuiAPI items() { return get().itemAndGuiApi; }
    public static ItemAndGuiAPI ui() { return get().itemAndGuiApi; }

    @Override
    public boolean onCommand(CommandSender sender, Command cmd, String label, String[] args) {
        if (!cmd.getName().equalsIgnoreCase("tengine")) return false;
        String sub = args.length > 0 ? args[0].toLowerCase() : "info";
        if (sub.equals("clear")) {
            modelApi.cleanupAll();
            entityApi.cleanupAll();
            sender.sendMessage("§a[TwilightCoreEngine] Все активные 3D-риги и сущности очищены.");
            return true;
        }
        if (sub.equals("demo") && sender instanceof Player p) {
            worldApi.buildArena(p.getLocation(), 10);
            modelApi.spawnDemoRig(p.getLocation().add(0, 1.5, 3));
            sender.sendMessage("§b[TwilightCoreEngine] Демо-арена и 3D-риг заспавнены!");
            return true;
        }
        sender.sendMessage("§6TwilightCoreEngine v1.0.0 | §fActive rigs: " + modelApi.activeCount() + " | Custom entities: " + entityApi.activeCount());
        return true;
    }
}
