# TwilightCoreEngine SDK Reference (`ru.twilightfox.engine.Engine`)

Подключение в `plugin.yml`: `depend: [TwilightCoreEngine]`

## 1. Координатные 3D-модели (`Engine.models()`)
- `RigInstance rig = Engine.models().spawn(Location origin)` — создать пустой 3D-риг.
- `rig.addBone(String name, Material mat, int customModelData, Vector3f offset, Vector3f scale)` — добавить кость (`ItemDisplay`).
- `rig.moveBone(String name, double x, double y, double z, float rx, float ry, float rz, int ticks)` — плавно переместить и повернуть кость по локальным координатам и углам Эйлера.
- `rig.moveTo(double x, double y, double z)` — переместить весь риг в мировые координаты.
- `rig.bezierMove(String bone, Vector3f p0, Vector3f p1, Vector3f p2, int steps)` — запустить движение кости по квадратичной кривой Безье.
- `rig.destroy()` — удалить риг.

## 2. Конструктор сущностей и боссов (`Engine.entities()`)
- `CustomEntityHandle mob = Engine.entities().create(String id, EntityType type)`
  - `.name(String title)` — отображаемое имя.
  - `.hp(double maxHp)` — здоровье.
  - `.speed(double speed)` — скорость передвижения.
  - `.model(boolean hideBase, Consumer<RigInstance> rigSetup)` — прикрепить 3D-риг и скрыть базовую модель.
  - `.ai(Consumer<CustomEntityHandle> tick)` — логика ИИ (вызывается каждые 2 тика).
  - `.onDeath(Consumer<EntityDeathEvent> handler)` — обработчик смерти.
  - `.spawn(Location loc)` — заспавнить сущность.

## 3. Физика и Action-мувмент (`Engine.physics()`)
- `Engine.physics().dash(LivingEntity entity, double power, double liftY, int invulnerableTicks)` — векторный рывок с i-frames неуязвимости.
- `Engine.physics().knockback(LivingEntity target, Location source, double force, double upY)` — физическое отбрасывание от точки.
- `Engine.physics().pullTo(Entity entity, Location target, double speed)` — притягивание (крюк-кошка).
- `List<LivingEntity> hit = Engine.physics().hitSphere(Location center, double radius, double damage, LivingEntity attacker)` — сферический хитбокс урона.
- `LivingEntity target = Engine.physics().rayTraceTarget(LivingEntity source, double range, double raySize)` — захват цели по взгляду.
- `Engine.physics().wallRun(Player player, boolean enabled)` — включить/выключить бег по стенам.

## 4. Генератор локаций и зон (`Engine.world()`)
- `Engine.world().buildArena(Location center, int radius)` — построить круглую арену из глубинного сланца со стенами.
- `Engine.world().platform(Location center, int halfSize, Material mat)` — построить квадратную платформу.
- `Engine.world().ringParticles(Location center, double radius, Particle particle, int points)` — кольцо частиц.
- `Engine.world().registerZone(String id, Location center, double radius, Consumer<Player> onEnter)` — триггер-зона входа игрока.

## 5. Предметы и GUI-меню (`Engine.items()` / `Engine.ui()`)
- `ItemStack item = Engine.items().registerItem(String id, Material mat).name(String name).modelData(int cmd).onUse(Consumer<Player> fn).onHit(BiConsumer<Player, EntityDamageByEntityEvent> fn).build()`
- `Engine.ui().menu(String title, int rows).button(int slot, Material mat, String label, Consumer<Player> onClick).open(Player p)`
