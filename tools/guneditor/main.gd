extends Node3D
# VoxWar Gun Editor - build first-person gun models voxel by voxel (2.5 mm voxels, same format the game loads).
# Saves go to  Documents/VoxWar Gun Editor/  as .vxf files the game reads directly.

const VS_CM := 0.25                     # one voxel = 2.5 mm
const CH := 16                          # mesh chunk size
const PARTS := ["Body", "Magazine", "Bolt / Slide", "Extra (cylinder etc.)"]
const PAL_RGB := [[0,0,0],[19,19,20],[43,43,43],[22,22,23],[112,64,31],[77,41,20],[158,133,94],[69,77,48],[77,38,31],[128,128,133],[199,153,64],[15,23,33],[255,31,20],[89,255,89],[77,87,51],[92,97,77],[235,235,224],[28,26,23],[158,115,87],[122,33,31],[38,59,117],[184,184,189],[26,26,26],[242,115,26],[122,102,71],[61,77,56],[56,28,13],[102,107,92],[51,48,43],[148,26,20],[133,102,56],[77,77,82]]
const PAL_NAMES := ["", "Black", "Grey", "Polymer", "Wood", "Dark wood", "Tan", "OD green", "Plum", "Steel", "Brass", "Glass", "Red", "Tritium", "Olive", "Grey green", "White", "Glove", "Skin", "Red sleeve", "Blue sleeve", "Chrome", "Rubber", "Orange", "FDE", "AWM green", "Old wood", "Gun green", "Cuff", "Shell red", "Dark brass", "Gunmetal"]
const DIRS := [Vector3i(1,0,0), Vector3i(-1,0,0), Vector3i(0,1,0), Vector3i(0,-1,0), Vector3i(0,0,1), Vector3i(0,0,-1)]
const SHADE := [0.80, 0.80, 1.0, 0.55, 0.68, 0.90]

var PAL := []
var vox := {}                      # Vector3i -> colour | part << 8
var chunks := {}                   # Vector4i(chunk, part) -> MeshInstance3D
var gun_root: Node3D
var part_nodes := []
var dirty := {}
var mat: StandardMaterial3D
var ghost_mat: StandardMaterial3D
var line_mat: StandardMaterial3D

var tool := "pencil"
var mode := "add"                  # add / erase / paint
var filled := true
var depth := 1
var mirror := true
var cur_col := 1
var cur_part := 0
var plane_axis := 0                # 0 side (X), 1 top (Y), 2 front (Z)
var plane_layer := 0
var muzzle = null
var eject = null
var gun_name := "my_gun"
var dirty_file := false

var undo_stack := []
var redo_stack := []
var act := {}                      # key -> [old, new] for the action being built

# camera
var cam: Camera3D
var target := Vector3(0, 0, -40)
var yaw := PI / 2                  # looking from +X (right side of the gun, muzzle to the right of the screen)
var pitch := 0.0
var dist := 260.0
var ortho := true

# drag state
var dragging := false
var drag_start := Vector3i()
var drag_axis := 0
var drag_layer := 0
var drag_sign := 1
var drag_end := Vector3i()
var preview_cells := []
var hover = null

# scene bits
var ghost: MeshInstance3D
var hover_box: MeshInstance3D
var grid_mesh: MeshInstance3D
var guide_mesh: MeshInstance3D
var muzzle_mi: MeshInstance3D
var eject_mi: MeshInstance3D

# UI
var ui: Control
var status: Label
var path_label: Label
var tool_buttons := {}
var mode_buttons := {}
var name_edit: LineEdit
var file_list: ItemList
var example_pick: OptionButton
var part_pick: OptionButton
var plane_pick: OptionButton
var layer_spin: SpinBox
var depth_spin: SpinBox
var col_label: Label
var swatches := []
var show_grid := true

func save_dir() -> String:
	var d := OS.get_system_dir(OS.SYSTEM_DIR_DOCUMENTS).path_join("VoxWar Gun Editor")
	DirAccess.make_dir_recursive_absolute(d)
	return d

# ------------------------------------------------------------------ setup
func _ready() -> void:
	for c in PAL_RGB: PAL.append(Color8(c[0], c[1], c[2]))
	mat = StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.vertex_color_use_as_albedo = true
	ghost_mat = StandardMaterial3D.new()
	ghost_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	ghost_mat.vertex_color_use_as_albedo = true
	ghost_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	ghost_mat.no_depth_test = false
	line_mat = StandardMaterial3D.new()
	line_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	line_mat.vertex_color_use_as_albedo = true
	line_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	var env := WorldEnvironment.new()
	var e := Environment.new()
	e.background_mode = Environment.BG_COLOR
	e.background_color = Color(0.40, 0.42, 0.46)
	env.environment = e
	add_child(env)
	cam = Camera3D.new()
	cam.near = 0.5
	cam.far = 6000.0
	add_child(cam)
	gun_root = Node3D.new(); add_child(gun_root)
	for i in 4:
		var pn := Node3D.new(); gun_root.add_child(pn); part_nodes.append(pn)
	ghost = MeshInstance3D.new(); add_child(ghost)
	hover_box = MeshInstance3D.new(); add_child(hover_box)
	grid_mesh = MeshInstance3D.new(); add_child(grid_mesh)
	guide_mesh = MeshInstance3D.new(); add_child(guide_mesh)
	muzzle_mi = _marker_mesh(Color(1, 0.15, 0.1)); gun_root.add_child(muzzle_mi)
	eject_mi = _marker_mesh(Color(1, 0.85, 0.1)); gun_root.add_child(eject_mi)
	_build_ui()
	_build_guides()
	_rebuild_grid()
	_update_camera()
	_refresh_files()
	_update_markers()
	_set_status("Ready.  Saves go to: " + save_dir())
	if "--selftest" in OS.get_cmdline_user_args(): _selftest(); return
	if "--shot" in OS.get_cmdline_user_args(): _shot(); return
	var t := Timer.new(); t.wait_time = 120; t.autostart = true; t.timeout.connect(_autosave); add_child(t)

func _marker_mesh(c: Color) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	var bm := BoxMesh.new(); bm.size = Vector3(1.3, 1.3, 1.3)
	var m := StandardMaterial3D.new(); m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED; m.albedo_color = c
	m.no_depth_test = true
	bm.material = m
	mi.mesh = bm
	mi.visible = false
	return mi

# ------------------------------------------------------------------ UI
func _btn(parent: Node, text: String, cb: Callable, tip := "") -> Button:
	var b := Button.new(); b.text = text; b.tooltip_text = tip; b.pressed.connect(cb); b.focus_mode = Control.FOCUS_NONE
	parent.add_child(b); return b

func _hdr(parent: Node, text: String) -> void:
	var l := Label.new(); l.text = text; l.add_theme_color_override("font_color", Color(1, 0.8, 0.35)); parent.add_child(l)

func _build_ui() -> void:
	var layer := CanvasLayer.new(); add_child(layer)
	ui = Control.new(); ui.set_anchors_preset(Control.PRESET_FULL_RECT); ui.mouse_filter = Control.MOUSE_FILTER_IGNORE; layer.add_child(ui)
	# left panel
	var panel := PanelContainer.new(); panel.position = Vector2(0, 0); panel.custom_minimum_size = Vector2(290, 0)
	panel.anchor_bottom = 1.0; panel.offset_bottom = -28
	ui.add_child(panel)
	var scroll := ScrollContainer.new(); scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED; panel.add_child(scroll)
	var v := VBoxContainer.new(); v.custom_minimum_size = Vector2(270, 0); scroll.add_child(v)

	_hdr(v, "GUN FILE")
	var nh := HBoxContainer.new(); v.add_child(nh)
	var nl := Label.new(); nl.text = "Name"; nh.add_child(nl)
	name_edit = LineEdit.new(); name_edit.text = gun_name; name_edit.size_flags_horizontal = Control.SIZE_EXPAND_FILL; nh.add_child(name_edit)
	var fh := HBoxContainer.new(); v.add_child(fh)
	_btn(fh, "New", _new_gun, "Start an empty gun")
	_btn(fh, "SAVE", _save, "Save to the saves folder (Ctrl+S)")
	_btn(fh, "Open Saves Folder", _open_folder, "Opens the folder with your saved guns in Explorer")
	path_label = Label.new(); path_label.autowrap_mode = TextServer.AUTOWRAP_ARBITRARY; path_label.add_theme_font_size_override("font_size", 11)
	path_label.text = "Saved in: " + save_dir(); v.add_child(path_label)
	var sl := Label.new(); sl.text = "Your saved guns (double-click to open):"; v.add_child(sl)
	file_list = ItemList.new(); file_list.custom_minimum_size = Vector2(0, 110); file_list.item_activated.connect(_open_saved); v.add_child(file_list)
	example_pick = OptionButton.new(); v.add_child(example_pick)
	example_pick.add_item("Load one of the game's guns as a start...")
	var d := DirAccess.open("res://examples")
	if d:
		var names := []
		for f in d.get_files():
			var f2 := f.trim_suffix(".remap").trim_suffix(".import")
			if f2.ends_with(".vxf") and not names.has(f2): names.append(f2)
		names.sort()
		for f in names: example_pick.add_item(f.get_basename())
	example_pick.item_selected.connect(_open_example)

	var ab := _btn(v, "ANIMATE RELOAD  (Tab)", _toggle_anim, "Open the reload animator")
	ab.add_theme_color_override("font_color", Color(0.5, 1, 0.6))
	_hdr(v, "TOOLS")
	var tg := GridContainer.new(); tg.columns = 2; v.add_child(tg)
	for t in [["pencil", "Pencil (B)"], ["line", "Line (L)"], ["rect", "Rectangle (R)"], ["circle", "Circle (C)"],
			["pick", "Eyedropper (I)"], ["muzzle", "Muzzle point (M)"], ["eject", "Shell ejection (J)"]]:
		var b := _btn(tg, t[1], _set_tool.bind(t[0])); b.toggle_mode = true; b.custom_minimum_size = Vector2(130, 0)
		tool_buttons[t[0]] = b
	var mh := HBoxContainer.new(); v.add_child(mh)
	for m in [["add", "Add (A)"], ["erase", "Erase (E)"], ["paint", "Paint (P)"]]:
		var b := _btn(mh, m[1], _set_mode.bind(m[0])); b.toggle_mode = true; mode_buttons[m[0]] = b
	var fill_cb := CheckBox.new(); fill_cb.text = "Filled rectangles / circles (F2)"; fill_cb.button_pressed = filled; fill_cb.focus_mode = Control.FOCUS_NONE
	fill_cb.toggled.connect(func(on): filled = on); v.add_child(fill_cb)
	var mir := CheckBox.new(); mir.text = "Mirror left/right (X)"; mir.button_pressed = mirror; mir.focus_mode = Control.FOCUS_NONE
	mir.toggled.connect(func(on): mirror = on; _rebuild_grid()); v.add_child(mir)
	mir.name = "MirrorCB"
	var dh := HBoxContainer.new(); v.add_child(dh)
	var dl := Label.new(); dl.text = "Thickness (layers)"; dh.add_child(dl)
	depth_spin = SpinBox.new(); depth_spin.min_value = 1; depth_spin.max_value = 64; depth_spin.value = depth
	depth_spin.value_changed.connect(func(x): depth = int(x)); dh.add_child(depth_spin)

	_hdr(v, "WORK PLANE (where you draw in empty space)")
	plane_pick = OptionButton.new(); v.add_child(plane_pick)
	for p in ["Side  (left/right layer)", "Top  (up/down layer)", "Front  (front/back layer)"]: plane_pick.add_item(p)
	plane_pick.item_selected.connect(func(i): plane_axis = i; _rebuild_grid())
	var lh := HBoxContainer.new(); v.add_child(lh)
	var ll := Label.new(); ll.text = "Layer  ( [ and ] )"; lh.add_child(ll)
	layer_spin = SpinBox.new(); layer_spin.min_value = -400; layer_spin.max_value = 400; layer_spin.value = 0
	layer_spin.value_changed.connect(func(x): plane_layer = int(x); _rebuild_grid()); lh.add_child(layer_spin)

	_hdr(v, "PART  (what moves in the animations)")
	part_pick = OptionButton.new(); v.add_child(part_pick)
	for p in PARTS: part_pick.add_item(p)
	part_pick.item_selected.connect(func(i): cur_part = i)

	_hdr(v, "COLOUR")
	col_label = Label.new(); v.add_child(col_label)
	var sg := GridContainer.new(); sg.columns = 8; v.add_child(sg)
	for i in range(1, 32):
		var b := Button.new(); b.custom_minimum_size = Vector2(30, 24); b.focus_mode = Control.FOCUS_NONE; b.tooltip_text = PAL_NAMES[i]
		var sb := StyleBoxFlat.new(); sb.bg_color = PAL[i]; sb.set_border_width_all(1); sb.border_color = Color(0.3, 0.3, 0.3)
		b.add_theme_stylebox_override("normal", sb); b.add_theme_stylebox_override("hover", sb)
		var sp := sb.duplicate(); sp.border_color = Color(1, 1, 1); sp.set_border_width_all(3)
		b.add_theme_stylebox_override("pressed", sp)
		b.toggle_mode = true
		b.pressed.connect(_set_col.bind(i))
		sg.add_child(b); swatches.append(b)

	_hdr(v, "VIEW")
	var vh := GridContainer.new(); vh.columns = 3; v.add_child(vh)
	_btn(vh, "Side (1)", _view.bind(0)); _btn(vh, "Front (2)", _view.bind(1)); _btn(vh, "Top (3)", _view.bind(2))
	_btn(vh, "3D (4)", _view.bind(3)); _btn(vh, "Frame (F)", _frame); _btn(vh, "Grid (G)", func(): show_grid = not show_grid; _rebuild_grid())
	var help := Label.new(); help.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART; help.add_theme_font_size_override("font_size", 11)
	help.text = "Right-drag: orbit   Middle-drag / Shift+Right-drag: pan   Wheel: zoom\nLeft-click/drag: use tool.  Click on a voxel face to build onto it; click empty space to build on the work plane.\nCtrl+Z undo, Ctrl+Y redo, Ctrl+S save.\nRed line = barrel axis. Red cube = muzzle (bullet leaves here). Yellow cube = shell ejection.\n1 small square = 2.5 mm, bright lines every 1 cm and 10 cm."
	v.add_child(help)

	# status bar
	var bar := PanelContainer.new(); bar.anchor_top = 1.0; bar.anchor_bottom = 1.0; bar.anchor_right = 1.0; bar.offset_top = -28; ui.add_child(bar)
	status = Label.new(); bar.add_child(status)
	_set_tool("pencil"); _set_mode("add"); _set_col(1)
	_build_anim_ui()

func _set_tool(t: String) -> void:
	tool = t
	for k in tool_buttons: tool_buttons[k].button_pressed = (k == t)

func _set_mode(m: String) -> void:
	mode = m
	for k in mode_buttons: mode_buttons[k].button_pressed = (k == m)

func _set_col(i: int) -> void:
	cur_col = i
	for j in swatches.size(): swatches[j].button_pressed = (j + 1 == i)
	col_label.text = "Colour: " + PAL_NAMES[i]

func _set_status(s: String) -> void:
	if status: status.text = s

# ------------------------------------------------------------------ camera
func _update_camera() -> void:
	var dir := Vector3(sin(yaw) * cos(pitch), sin(pitch), cos(yaw) * cos(pitch))
	cam.position = target + dir * dist
	var up := Vector3.UP
	if abs(pitch) > 1.55: up = Vector3(-1, 0, 0)
	cam.look_at(target, up)
	if ortho:
		cam.projection = Camera3D.PROJECTION_ORTHOGONAL
		cam.size = dist * 0.75
	else:
		cam.projection = Camera3D.PROJECTION_PERSPECTIVE
		cam.fov = 45

func _view(k: int) -> void:
	match k:
		0: yaw = PI / 2; pitch = 0.0; ortho = true; plane_pick.select(0); plane_axis = 0
		1: yaw = PI; pitch = 0.0; ortho = true; plane_pick.select(2); plane_axis = 2     # looking down the barrel from the muzzle side
		2: yaw = PI / 2; pitch = 1.5699; ortho = true; plane_pick.select(1); plane_axis = 1
		3: yaw = PI / 2 + 0.7; pitch = 0.45; ortho = false
	_rebuild_grid(); _update_camera()

func _frame() -> void:
	if vox.is_empty():
		target = Vector3(0, 0, -40); dist = 260
	else:
		var mn := Vector3(1e9, 1e9, 1e9); var mx := -mn
		for k in vox:
			mn = mn.min(Vector3(k)); mx = mx.max(Vector3(k) + Vector3.ONE)
		target = (mn + mx) * 0.5
		dist = max((mx - mn).length() * 0.9, 40.0)
	_update_camera()

# ------------------------------------------------------------------ input
var orbiting := false
var panning := false

func _unhandled_input(ev: InputEvent) -> void:
	if ev is InputEventMouseButton:
		var mb := ev as InputEventMouseButton
		if mb.button_index == MOUSE_BUTTON_WHEEL_UP and mb.pressed:
			_zoom(0.88, mb.position)
		elif mb.button_index == MOUSE_BUTTON_WHEEL_DOWN and mb.pressed:
			_zoom(1.0 / 0.88, mb.position)
		elif mb.button_index == MOUSE_BUTTON_RIGHT:
			if mb.shift_pressed: panning = mb.pressed
			else: orbiting = mb.pressed
		elif mb.button_index == MOUSE_BUTTON_MIDDLE:
			panning = mb.pressed
		elif mb.button_index == MOUSE_BUTTON_LEFT:
			if mb.pressed: _press(mb.position)
			else: _release(mb.position)
	elif ev is InputEventMouseMotion:
		var mm := ev as InputEventMouseMotion
		if orbiting:
			yaw -= mm.relative.x * 0.008
			pitch = clamp(pitch + mm.relative.y * 0.008, -1.5699, 1.5699)
			if ortho and not (abs(pitch) < 0.001 or abs(abs(pitch) - 1.5699) < 0.01): ortho = false
			_update_camera()
		elif panning:
			var s := dist * 0.0021 if not ortho else cam.size / get_viewport().get_visible_rect().size.y
			target += (-cam.global_transform.basis.x * mm.relative.x + cam.global_transform.basis.y * mm.relative.y) * s
			_update_camera()
		else:
			_move(mm.position)
	elif ev is InputEventKey and ev.pressed and not ev.echo:
		_key(ev as InputEventKey)

func _zoom(f: float, at: Vector2) -> void:
	# zoom toward the cursor
	var before = _plane_point_screen(at)
	dist = clamp(dist * f, 6.0, 3000.0)
	_update_camera()
	var after = _plane_point_screen(at)
	if before != null and after != null:
		target += before - after
		_update_camera()

func _plane_point_screen(at: Vector2) -> Variant:
	var o := cam.project_ray_origin(at); var d := cam.project_ray_normal(at)
	var n := -cam.global_transform.basis.z
	var denom := d.dot(n)
	if abs(denom) < 1e-6: return null
	var t := (target - o).dot(n) / denom
	return o + d * t

func _key(k: InputEventKey) -> void:
	if name_edit.has_focus(): return
	if k.ctrl_pressed:
		match k.keycode:
			KEY_Z: _undo()
			KEY_Y: _redo()
			KEY_S: _save()
		return
	if k.keycode == KEY_TAB: _toggle_anim(); return
	if anim_mode:
		match k.keycode:
			KEY_SPACE: _play_toggle()
			KEY_K: _set_key()
			KEY_DELETE: _del_key()
			KEY_COMMA: _step_key(-1)
			KEY_PERIOD: _step_key(1)
		if k.keycode in [KEY_1, KEY_2, KEY_3, KEY_4, KEY_F]: pass
		else: return
	match k.keycode:
		KEY_B: _set_tool("pencil")
		KEY_L: _set_tool("line")
		KEY_R: _set_tool("rect")
		KEY_C: _set_tool("circle")
		KEY_I: _set_tool("pick")
		KEY_M: _set_tool("muzzle")
		KEY_J: _set_tool("eject")
		KEY_A: _set_mode("add")
		KEY_E: _set_mode("erase")
		KEY_P: _set_mode("paint")
		KEY_F: _frame()
		KEY_G: show_grid = not show_grid; _rebuild_grid()
		KEY_X:
			mirror = not mirror
			var cb = ui.find_child("MirrorCB", true, false)
			if cb: cb.set_pressed_no_signal(mirror)
			_rebuild_grid()
		KEY_1: _view(0)
		KEY_2: _view(1)
		KEY_3: _view(2)
		KEY_4: _view(3)
		KEY_BRACKETLEFT: layer_spin.value -= 1
		KEY_BRACKETRIGHT: layer_spin.value += 1
		KEY_F2: filled = not filled

# ------------------------------------------------------------------ picking
func _ray(at: Vector2) -> Array:
	return [cam.project_ray_origin(at), cam.project_ray_normal(at)]

func _cast(o: Vector3, d: Vector3) -> Variant:
	# voxel DDA (Amanatides & Woo), returns {cell, n} or null
	if vox.is_empty(): return null
	# start where the ray enters the model's bounding box to keep the walk short
	var p := Vector3i(floor(o.x), floor(o.y), floor(o.z))
	var step := Vector3i(1 if d.x > 0 else -1, 1 if d.y > 0 else -1, 1 if d.z > 0 else -1)
	var tmax := Vector3(INF, INF, INF); var tdel := Vector3(INF, INF, INF)
	for a in 3:
		if abs(d[a]) > 1e-9:
			var nb: float = (p[a] + (1 if d[a] > 0 else 0)) - o[a]
			tmax[a] = nb / d[a]
			tdel[a] = abs(1.0 / d[a])
	var n := Vector3i()
	for i in 9000:
		if vox.has(p): return {"cell": p, "n": n}
		var a := 0
		if tmax.y < tmax[a]: a = 1
		if tmax.z < tmax[a]: a = 2
		p[a] += step[a]
		tmax[a] += tdel[a]
		n = Vector3i(); n[a] = -step[a]
	return null

func _plane_cell(o: Vector3, d: Vector3, axis: int, layer: int) -> Variant:
	if abs(d[axis]) < 1e-9: return null
	var t: float = (layer + 0.5 - o[axis]) / d[axis]
	if t < 0: return null
	var q := o + d * t
	var c := Vector3i(floor(q.x), floor(q.y), floor(q.z)); c[axis] = layer
	return c

# where a click lands: returns {cell, axis, layer, sign, hit}
func _target(at: Vector2) -> Variant:
	var r := _ray(at)
	var h: Variant = _cast(r[0], r[1])
	if h != null:
		var n: Vector3i = h["n"]
		var axis := 0 if n.x != 0 else (1 if n.y != 0 else 2)
		var sgn: int = n[axis]
		var hit_cell: Vector3i = h["cell"]
		var cell: Vector3i = hit_cell if (mode != "add" or tool in ["pick"]) else hit_cell + n
		return {"cell": cell, "axis": axis, "layer": cell[axis], "sign": sgn if mode == "add" else -sgn, "hit": hit_cell}
	var c = _plane_cell(r[0], r[1], plane_axis, plane_layer)
	if c == null: return null
	var s := -1 if r[1][plane_axis] > 0 else 1
	return {"cell": c, "axis": plane_axis, "layer": plane_layer, "sign": s, "hit": null}

# ------------------------------------------------------------------ shapes
func _shape_cells(a: Vector3i, b: Vector3i, axis: int) -> Array:
	var u := (axis + 1) % 3; var w := (axis + 2) % 3
	var out := []
	var flat := []
	match tool:
		"pencil":
			flat.append([a[u], a[w]])
		"line":
			var x0: int = a[u]; var y0: int = a[w]; var x1: int = b[u]; var y1: int = b[w]
			var dx: int = abs(x1 - x0); var dy: int = -abs(y1 - y0)
			var sx := 1 if x0 < x1 else -1; var sy := 1 if y0 < y1 else -1
			var err := dx + dy
			while true:
				flat.append([x0, y0])
				if x0 == x1 and y0 == y1: break
				var e2 := 2 * err
				if e2 >= dy: err += dy; x0 += sx
				if e2 <= dx: err += dx; y0 += sy
		"rect":
			var u0: int = min(a[u], b[u]); var u1: int = max(a[u], b[u]); var w0: int = min(a[w], b[w]); var w1: int = max(a[w], b[w])
			for i in range(u0, u1 + 1):
				for j in range(w0, w1 + 1):
					if filled or i == u0 or i == u1 or j == w0 or j == w1: flat.append([i, j])
		"circle":
			var r := Vector2(b[u] - a[u], b[w] - a[w]).length()
			var ri := int(ceil(r)) + 1
			for i in range(-ri, ri + 1):
				for j in range(-ri, ri + 1):
					var d2 := float(i * i + j * j)
					if d2 <= (r + 0.5) * (r + 0.5) and (filled or d2 >= (r - 0.5) * (r - 0.5)):
						flat.append([a[u] + i, a[w] + j])
	for f in flat:
		var c := Vector3i(); c[u] = f[0]; c[w] = f[1]
		for k in depth:
			var c2 := c; c2[axis] = a[axis] + k * drag_sign
			out.append(c2)
	if mirror:
		var m := []
		for c in out:
			var c2: Vector3i = c; c2.x = -1 - c.x
			if c2 != c: m.append(c2)
		out.append_array(m)
	return out

func _press(at: Vector2) -> void:
	if anim_mode: return
	var t = _target(at)
	if t == null: return
	var cell: Vector3i = t["cell"]
	match tool:
		"pick":
			if t["hit"] != null:
				var v: int = vox[t["hit"]]
				_set_col(v & 255); cur_part = v >> 8; part_pick.select(cur_part)
			return
		"muzzle":
			muzzle = cell; _update_markers(); dirty_file = true
			_set_status("Muzzle point set at " + _cm(cell)); return
		"eject":
			eject = cell; _update_markers(); dirty_file = true
			_set_status("Shell ejection point set at " + _cm(cell)); return
	dragging = true
	drag_start = cell; drag_end = cell
	drag_axis = t["axis"]; drag_layer = t["layer"]; drag_sign = t["sign"]
	act = {}
	if tool == "pencil":
		_apply(_shape_cells(cell, cell, drag_axis))
	else:
		_show_preview()

func _move(at: Vector2) -> void:
	if dragging:
		var r := _ray(at)
		var c = _plane_cell(r[0], r[1], drag_axis, drag_layer)
		if c == null: return
		if tool == "pencil":
			if c != drag_end:
				# connect with a line so fast strokes don't leave gaps
				var keep := tool
				tool = "line"
				_apply(_shape_cells(drag_end, c, drag_axis))
				tool = keep
				drag_end = c
		else:
			if c != drag_end:
				drag_end = c
				_show_preview()
		_set_status(_shape_info())
	else:
		var t = _target(at)
		hover = t["cell"] if t != null else null
		_update_hover()
		if hover != null: _set_status("Cursor  " + _cm(hover) + "     voxels: %d" % vox.size())

func _release(_at: Vector2) -> void:
	if not dragging: return
	dragging = false
	if tool != "pencil":
		_apply(_shape_cells(drag_start, drag_end, drag_axis))
	ghost.mesh = null
	_commit()

func _shape_info() -> String:
	var u := (drag_axis + 1) % 3; var w := (drag_axis + 2) % 3
	var du: int = abs(drag_end[u] - drag_start[u]) + 1; var dw: int = abs(drag_end[w] - drag_start[w]) + 1
	match tool:
		"rect": return "Rectangle %.2f x %.2f cm  (%d x %d voxels)" % [du * VS_CM, dw * VS_CM, du, dw]
		"circle":
			var r := Vector2(drag_end[u] - drag_start[u], drag_end[w] - drag_start[w]).length()
			return "Circle diameter %.2f cm  (radius %.1f voxels)" % [(2 * r + 1) * VS_CM, r]
		"line": return "Line %.2f cm" % (Vector2(du, dw).length() * VS_CM)
	return ""

func _cm(c: Vector3i) -> String:
	return "x %.2f  y %.2f  z %.2f cm" % [(c.x + 0.5) * VS_CM, (c.y + 0.5) * VS_CM, (c.z + 0.5) * VS_CM]

# ------------------------------------------------------------------ editing
func _set_vox(k: Vector3i, v: int) -> void:
	var old: int = vox.get(k, 0)
	if old == v: return
	if not act.has(k): act[k] = [old, v]
	else: act[k][1] = v
	if v == 0: vox.erase(k)
	else: vox[k] = v
	_mark(k)

func _mark(k: Vector3i) -> void:
	var ck := Vector3i(floori(k.x / float(CH)), floori(k.y / float(CH)), floori(k.z / float(CH)))
	dirty[ck] = true
	for a in 3:
		var r: int = posmod(k[a], CH)
		if r == 0:
			var c2 := ck; c2[a] -= 1; dirty[c2] = true
		elif r == CH - 1:
			var c2 := ck; c2[a] += 1; dirty[c2] = true

func _apply(cells: Array) -> void:
	var val := cur_col | (cur_part << 8)
	for c in cells:
		match mode:
			"add": _set_vox(c, val)
			"erase": _set_vox(c, 0)
			"paint":
				if vox.has(c): _set_vox(c, val)
	_flush()

func _commit() -> void:
	if act.is_empty(): return
	undo_stack.append(act); redo_stack.clear(); act = {}
	if undo_stack.size() > 200: undo_stack.pop_front()
	dirty_file = true

func _undo() -> void:
	if undo_stack.is_empty(): return
	var a: Dictionary = undo_stack.pop_back()
	for k in a:
		var v: int = a[k][0]
		if v == 0: vox.erase(k)
		else: vox[k] = v
		_mark(k)
	redo_stack.append(a); _flush()

func _redo() -> void:
	if redo_stack.is_empty(): return
	var a: Dictionary = redo_stack.pop_back()
	for k in a:
		var v: int = a[k][1]
		if v == 0: vox.erase(k)
		else: vox[k] = v
		_mark(k)
	undo_stack.append(a); _flush()

# ------------------------------------------------------------------ meshing
func _flush() -> void:
	for ck in dirty: _build_chunk(ck)
	dirty.clear()

func _build_chunk(ck: Vector3i) -> void:
	var vs := [PackedVector3Array(), PackedVector3Array(), PackedVector3Array(), PackedVector3Array()]
	var cs := [PackedColorArray(), PackedColorArray(), PackedColorArray(), PackedColorArray()]
	var base := ck * CH
	for x in CH:
		for y in CH:
			for z in CH:
				var p := base + Vector3i(x, y, z)
				if not vox.has(p): continue
				var v: int = vox[p]
				var col: Color = PAL[v & 255]
				var part: int = clampi(v >> 8, 0, 3)
				for f in 6:
					var nb: int = vox.get(p + DIRS[f], 0)
					if nb != 0 and (nb >> 8) == part: continue
					var c: Color = col * SHADE[f]
					if part == 1: c = c.lerp(Color(0.2, 0.35, 1.0), 0.12)
					elif part == 2: c = c.lerp(Color(1.0, 0.3, 0.2), 0.12)
					elif part == 3: c = c.lerp(Color(0.3, 1.0, 0.3), 0.12)
					c.a = 1.0
					_quad(vs[part], cs[part], Vector3(p), f, c)
	for part in 4:
		var key := Vector4i(ck.x, ck.y, ck.z, part)
		var mi: MeshInstance3D = chunks.get(key)
		var verts: PackedVector3Array = vs[part]
		if verts.is_empty():
			if mi: mi.queue_free(); chunks.erase(key)
			continue
		if mi == null:
			mi = MeshInstance3D.new(); part_nodes[part].add_child(mi); chunks[key] = mi
		var arr := []; arr.resize(Mesh.ARRAY_MAX)
		arr[Mesh.ARRAY_VERTEX] = verts; arr[Mesh.ARRAY_COLOR] = cs[part]
		var am := ArrayMesh.new(); am.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
		am.surface_set_material(0, mat)
		mi.mesh = am

func _quad(verts: PackedVector3Array, cols: PackedColorArray, p: Vector3, f: int, c: Color) -> void:
	var q: Array
	match f:
		0: q = [Vector3(1,0,0), Vector3(1,1,0), Vector3(1,1,1), Vector3(1,0,1)]
		1: q = [Vector3(0,0,1), Vector3(0,1,1), Vector3(0,1,0), Vector3(0,0,0)]
		2: q = [Vector3(0,1,0), Vector3(0,1,1), Vector3(1,1,1), Vector3(1,1,0)]
		3: q = [Vector3(0,0,0), Vector3(1,0,0), Vector3(1,0,1), Vector3(0,0,1)]
		4: q = [Vector3(1,0,1), Vector3(1,1,1), Vector3(0,1,1), Vector3(0,0,1)]
		5: q = [Vector3(0,0,0), Vector3(0,1,0), Vector3(1,1,0), Vector3(1,0,0)]
	for i in [0, 2, 1, 0, 3, 2]:
		verts.append(p + q[i]); cols.append(c)

func _rebuild_all() -> void:
	for ck in chunks: chunks[ck].queue_free()
	chunks.clear(); dirty.clear()
	for k in vox:
		dirty[Vector3i(floori(k.x / float(CH)), floori(k.y / float(CH)), floori(k.z / float(CH)))] = true
	_flush()

func _show_preview() -> void:
	var cells := _shape_cells(drag_start, drag_end, drag_axis)
	var verts := PackedVector3Array(); var cols := PackedColorArray()
	var c: Color = PAL[cur_col]
	if mode == "erase": c = Color(1, 0.2, 0.2)
	c.a = 0.55
	var n := 0
	for p in cells:
		n += 1
		if n > 30000: break
		for f in 6: _quad(verts, cols, Vector3(p), f, c)
	if verts.is_empty(): ghost.mesh = null; return
	var arr := []; arr.resize(Mesh.ARRAY_MAX); arr[Mesh.ARRAY_VERTEX] = verts; arr[Mesh.ARRAY_COLOR] = cols
	var am := ArrayMesh.new(); am.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr); am.surface_set_material(0, ghost_mat)
	ghost.mesh = am

func _update_hover() -> void:
	if hover == null: hover_box.mesh = null; return
	var im := ImmediateMesh.new()
	im.surface_begin(Mesh.PRIMITIVE_LINES, line_mat)
	var p := Vector3(hover)
	var corners := []
	for i in 8: corners.append(p + Vector3(i & 1, (i >> 1) & 1, (i >> 2) & 1))
	for e in [[0,1],[2,3],[4,5],[6,7],[0,2],[1,3],[4,6],[5,7],[0,4],[1,5],[2,6],[3,7]]:
		im.surface_set_color(Color(1, 1, 1)); im.surface_add_vertex(corners[e[0]])
		im.surface_set_color(Color(1, 1, 1)); im.surface_add_vertex(corners[e[1]])
	im.surface_end()
	hover_box.mesh = im

func _rebuild_grid() -> void:
	if not show_grid: grid_mesh.mesh = null; return
	var im := ImmediateMesh.new()
	im.surface_begin(Mesh.PRIMITIVE_LINES, line_mat)
	var a := plane_axis; var u := (a + 1) % 3; var w := (a + 2) % 3
	var lo := {0: -64, 1: -280, 2: -520}; var hi := {0: 64, 1: 88, 2: 320}
	var off := plane_layer + 0.5
	for pass_axis in [u, w]:
		var other := w if pass_axis == u else u
		for i in range(lo[pass_axis], hi[pass_axis] + 1):
			var col := Color(1, 1, 1, 0.05)
			if i % 40 == 0: col = Color(1, 1, 1, 0.35)
			elif i % 4 == 0: col = Color(1, 1, 1, 0.13)
			var p0 := Vector3(); var p1 := Vector3()
			p0[a] = off; p1[a] = off
			p0[pass_axis] = i; p1[pass_axis] = i
			p0[other] = lo[other]; p1[other] = hi[other]
			im.surface_set_color(col); im.surface_add_vertex(p0)
			im.surface_set_color(col); im.surface_add_vertex(p1)
	im.surface_end()
	grid_mesh.mesh = im

func _build_guides() -> void:
	var im := ImmediateMesh.new()
	im.surface_begin(Mesh.PRIMITIVE_LINES, line_mat)
	# barrel axis (bore line, through the origin, pointing forward = -z)
	im.surface_set_color(Color(1, 0.2, 0.2, 0.9)); im.surface_add_vertex(Vector3(0, 0, 80))
	im.surface_set_color(Color(1, 0.2, 0.2, 0.9)); im.surface_add_vertex(Vector3(0, 0, -520))
	# origin cross (above the trigger)
	for d in [Vector3(1, 0, 0), Vector3(0, 1, 0)]:
		im.surface_set_color(Color(0.3, 1, 0.3, 0.9)); im.surface_add_vertex(-d * 6)
		im.surface_set_color(Color(0.3, 1, 0.3, 0.9)); im.surface_add_vertex(d * 6)
	im.surface_end()
	guide_mesh.mesh = im

func _update_markers() -> void:
	muzzle_mi.visible = muzzle != null
	if muzzle != null: muzzle_mi.position = Vector3(muzzle) + Vector3(0.5, 0.5, 0.5)
	eject_mi.visible = eject != null
	if eject != null: eject_mi.position = Vector3(eject) + Vector3(0.5, 0.5, 0.5)

# ------------------------------------------------------------------ files (.vxf - the game's own format)
func _new_gun() -> void:
	vox.clear(); muzzle = null; eject = null; undo_stack.clear(); redo_stack.clear()
	_anim_load(null)
	gun_name = "my_gun"; name_edit.text = gun_name
	_rebuild_all(); _update_markers(); _frame()
	_set_status("New gun.")

func _clean_name() -> String:
	var n := name_edit.text.strip_edges()
	var out := ""
	for ch in n:
		if ch.is_valid_identifier() or ch in "0123456789-_ ": out += ch
	out = out.strip_edges().replace(" ", "_")
	return out if out != "" else "my_gun"

func _save() -> void:
	gun_name = _clean_name(); name_edit.text = gun_name
	var path := save_dir().path_join(gun_name + ".vxf")
	var err := _write_vxf(path)
	if err != OK:
		_set_status("SAVE FAILED (%s) - %s" % [error_string(err), path]); return
	dirty_file = false
	_refresh_files()
	var warn := ""
	if muzzle == null: warn += "  (no muzzle point set yet - use M)"
	if eject == null: warn += "  (no shell ejection point yet - use J)"
	_set_status("Saved  " + path + warn)

func _autosave() -> void:
	if dirty_file and not vox.is_empty():
		var d := save_dir().path_join("autosave"); DirAccess.make_dir_recursive_absolute(d)
		_write_vxf(d.path_join(_clean_name() + "_autosave.vxf"))

func _write_vxf(path: String) -> int:
	var meta := {"editor": "VoxWar Gun Editor 1.0", "name": _clean_name()}
	if muzzle != null: meta["muzzle"] = [(muzzle.x + 0.5) * VS_CM, (muzzle.y + 0.5) * VS_CM, (muzzle.z + 0.5) * VS_CM]
	if eject != null:
		meta["eject"] = [(eject.x + 0.5) * VS_CM, (eject.y + 0.5) * VS_CM, (eject.z + 0.5) * VS_CM]
		meta["eject_dir"] = [1.0, 0.5, 0.1] if eject.x >= 0 else [-1.0, 0.5, 0.1]
	if not keys.is_empty() or not events.is_empty():
		meta["reload"] = _anim_meta()
	var f := FileAccess.open(path, FileAccess.WRITE)
	if f == null: return FileAccess.get_open_error()
	var js := JSON.stringify(meta).to_utf8_buffer()
	f.store_buffer("VXF1".to_ascii_buffer())
	f.store_32(js.size()); f.store_buffer(js)
	# runs along z per part
	var by_part := [[], [], [], []]
	var keys := vox.keys()
	keys.sort_custom(func(a, b): return a.x < b.x or (a.x == b.x and (a.y < b.y or (a.y == b.y and a.z < b.z))))
	for part in 4:
		var runs := []
		var i := 0
		var n := keys.size()
		while i < n:
			var k: Vector3i = keys[i]
			var v: int = vox[k]
			if (v >> 8) != part: i += 1; continue
			var z0 := k.z; var z1 := k.z
			var j := i + 1
			while j < n:
				var k2: Vector3i = keys[j]
				var v2: int = vox[k2]
				if k2.x == k.x and k2.y == k.y and k2.z == z1 + 1 and v2 == v: z1 += 1; j += 1
				else: break
			runs.append([k.x, k.y, z0, z1 + 1, v & 255])
			i = j
		f.store_32(runs.size())
		for r in runs:
			for q in r: f.store_16(q & 0xFFFF)
	f.close()
	return OK

func _read_vxf(path: String) -> bool:
	var f := FileAccess.open(path, FileAccess.READ)
	if f == null: return false
	if f.get_buffer(4).get_string_from_ascii() != "VXF1": return false
	var n := f.get_32()
	var meta = JSON.parse_string(f.get_buffer(n).get_string_from_utf8())
	vox.clear()
	for part in 4:
		if f.eof_reached(): break
		var c := f.get_32()
		for i in c:
			var x := _s16(f.get_16()); var y := _s16(f.get_16()); var z0 := _s16(f.get_16()); var z1 := _s16(f.get_16()); var col := _s16(f.get_16())
			for z in range(z0, z1): vox[Vector3i(x, y, z)] = col | (part << 8)
	f.close()
	muzzle = null; eject = null
	if meta is Dictionary:
		if meta.has("muzzle"): muzzle = _cell_of(meta["muzzle"])
		if meta.has("eject"): eject = _cell_of(meta["eject"])
	_anim_load(meta.get("reload") if meta is Dictionary else null)
	undo_stack.clear(); redo_stack.clear(); dirty_file = false
	_rebuild_all(); _update_markers(); _frame()
	return true

func _s16(v: int) -> int:
	return v - 65536 if v >= 32768 else v

func _cell_of(a) -> Vector3i:
	return Vector3i(floori(a[0] / VS_CM), floori(a[1] / VS_CM), floori(a[2] / VS_CM))

func _refresh_files() -> void:
	file_list.clear()
	var d := DirAccess.open(save_dir())
	if d == null: return
	var fs := []
	for f in d.get_files():
		if f.ends_with(".vxf"): fs.append(f)
	fs.sort()
	for f in fs: file_list.add_item(f.get_basename())

func _open_saved(i: int) -> void:
	var nm := file_list.get_item_text(i)
	_set_status("Loading " + nm + " ...")
	await get_tree().process_frame
	if _read_vxf(save_dir().path_join(nm + ".vxf")):
		gun_name = nm; name_edit.text = nm
		_set_status("Opened " + nm + "   (%d voxels)" % vox.size())

func _open_example(i: int) -> void:
	if i <= 0: return
	var nm := example_pick.get_item_text(i)
	example_pick.select(0)
	_set_status("Loading " + nm + " ... (big guns take a few seconds)")
	await get_tree().process_frame
	await get_tree().process_frame
	if _read_vxf("res://examples/" + nm + ".vxf"):
		gun_name = nm + "_edit"; name_edit.text = gun_name
		_set_status("Opened the game's " + nm + "   (%d voxels).  Saving writes a copy into your saves folder." % vox.size())

func _open_folder() -> void:
	OS.shell_open(save_dir())
	_set_status("Opened " + save_dir())


func _selftest() -> void:
	print("load deagle: ", _read_vxf("res://examples/deagle.vxf"), " voxels ", vox.size(), " muzzle ", muzzle, " eject ", eject)
	var n0 := vox.size()
	_write_vxf("/tmp/ge_test.vxf"); _read_vxf("/tmp/ge_test.vxf")
	print("roundtrip same count: ", vox.size() == n0)
	_new_gun()
	mirror = true; depth = 4; filled = true; mode = "add"; drag_sign = 1
	tool = "rect"; act = {}; _apply(_shape_cells(Vector3i(0, 0, 0), Vector3i(0, 8, -20), 0)); _commit()
	print("rect 9x21x4 mirrored = 1512 -> ", vox.size())
	tool = "circle"; depth = 1; mirror = false; act = {}; _apply(_shape_cells(Vector3i(0, 20, 0), Vector3i(0, 30, 0), 0)); _commit()
	print("circle r10 adds ~", vox.size() - 1512, " (pi*10.5^2 ~ 346)")
	tool = "line"; act = {}; _apply(_shape_cells(Vector3i(0, -10, 0), Vector3i(0, -10, -40), 0)); _commit()
	print("line 41 -> ", vox.size() - 1512)
	_undo(); print("undo line -> ", vox.size())
	muzzle = Vector3i(0, 0, -30); eject = Vector3i(4, 2, -5)
	_write_vxf("/tmp/ge_test2.vxf"); _read_vxf("/tmp/ge_test2.vxf")
	print("markers after reload ", muzzle, " ", eject, " voxels ", vox.size(), " chunks ", chunks.size())
	_toggle_anim()
	anim_t = 0.0; pose = _zero_pose(); _set_key()
	anim_t = 1.0; pose = _zero_pose(); pose["mag_y"] = -10.0; pose["mag_visible"] = 0.0; pose["bolt"] = 1.0; _set_key()
	events.append([0.3, "mag_out"])
	_write_vxf("/tmp/ge_test3.vxf"); _read_vxf("/tmp/ge_test3.vxf")
	print("anim keys after reload ", keys.size(), " sounds ", events.size(), " mid pose mag_y ", _pose_at(0.5)["mag_y"])
	get_tree().quit()


func _shot() -> void:
	_read_vxf("res://examples/m4.vxf")
	hover = Vector3i(0, 10, -20); _update_hover()
	for i in 10: await get_tree().process_frame
	get_viewport().get_texture().get_image().save_png("/tmp/ge_shot.png")
	get_tree().quit()


# ================================================================== reload animator
# A pose = gun move/turn, magazine move/turn/visible, bolt/slide travel, extra-part (cylinder) move/turn.
# Keys store whole poses at times; in between, every value eases smoothly from one key to the next.
const CHANS := ["gun_x", "gun_y", "gun_z", "gun_pitch", "gun_yaw", "gun_roll",
	"mag_x", "mag_y", "mag_z", "mag_pitch", "mag_yaw", "mag_roll", "mag_visible",
	"bolt",
	"ext_x", "ext_y", "ext_z", "ext_pitch", "ext_yaw", "ext_roll"]
const CHAN_LABEL := {"gun_x": "Move right", "gun_y": "Move up", "gun_z": "Move back", "gun_pitch": "Tilt up", "gun_yaw": "Turn left", "gun_roll": "Roll",
	"mag_x": "Move right", "mag_y": "Move up", "mag_z": "Move back", "mag_pitch": "Tilt", "mag_yaw": "Turn", "mag_roll": "Roll",
	"ext_x": "Move right", "ext_y": "Move up", "ext_z": "Move back", "ext_pitch": "Tilt", "ext_yaw": "Turn", "ext_roll": "Spin / swing"}
const SOUNDS := ["mag_out", "mag_in", "mag_slap", "pouch", "bolt_back", "bolt_fwd", "bolt_up", "bolt_down", "slide", "slide_fwd", "pump_back", "pump_fwd",
	"cyl_open", "cyl_close", "eject", "shell", "clip", "clip_out", "cover_open", "cover_close", "belt", "button", "rocket_in", "wind"]

var anim_mode := false
var keys := []                     # [{t, p}] sorted by t
var events := []                   # [[t, sound]]
var anim_len := 2.5
var anim_t := 0.0
var playing := false
var auto_key := true
var pose := {}
var bolt_travel := 6.0             # cm the bolt/slide moves at "bolt = 1"
var bolt_axis := 0                 # 0 back (+z), 1 forward, 2 up, 3 right
var anim_panel: PanelContainer
var time_slider: HSlider
var time_label: Label
var len_spin: SpinBox
var play_btn: Button
var key_strip: Control
var chan_ctl := {}
var event_list: ItemList
var sound_pick: OptionButton
var updating_ui := false

func _zero_pose() -> Dictionary:
	var p := {}
	for c in CHANS: p[c] = 0.0
	p["mag_visible"] = 1.0
	return p

func _build_anim_ui() -> void:
	pose = _zero_pose()
	anim_panel = PanelContainer.new()
	anim_panel.anchor_top = 1.0; anim_panel.anchor_bottom = 1.0; anim_panel.anchor_right = 1.0
	anim_panel.offset_left = 292; anim_panel.offset_top = -300; anim_panel.offset_bottom = -30
	anim_panel.visible = false
	ui.add_child(anim_panel)
	var v := VBoxContainer.new(); anim_panel.add_child(v)
	# transport row
	var r1 := HBoxContainer.new(); v.add_child(r1)
	play_btn = _btn(r1, "Play (Space)", _play_toggle)
	_btn(r1, "|< Prev key (,)", _step_key.bind(-1)); _btn(r1, "Next key (.) >|", _step_key.bind(1))
	_btn(r1, "SET KEY (K)", _set_key, "Store the current pose at this time")
	_btn(r1, "Delete key (Del)", _del_key)
	var ak := CheckBox.new(); ak.text = "Auto key"; ak.button_pressed = auto_key; ak.focus_mode = Control.FOCUS_NONE
	ak.tooltip_text = "Changing a value automatically stores a key at the current time"
	ak.toggled.connect(func(on): auto_key = on); r1.add_child(ak)
	var ll := Label.new(); ll.text = "   Length (s)"; r1.add_child(ll)
	len_spin = SpinBox.new(); len_spin.min_value = 0.3; len_spin.max_value = 10; len_spin.step = 0.05; len_spin.value = anim_len
	len_spin.value_changed.connect(func(x): anim_len = x; time_slider.max_value = x; key_strip.queue_redraw()); r1.add_child(len_spin)
	_btn(r1, "Clear all", _anim_clear, "Remove every key and sound")
	# time row
	var r2 := HBoxContainer.new(); v.add_child(r2)
	time_label = Label.new(); time_label.custom_minimum_size = Vector2(70, 0); r2.add_child(time_label)
	var tv := VBoxContainer.new(); tv.size_flags_horizontal = Control.SIZE_EXPAND_FILL; r2.add_child(tv)
	time_slider = HSlider.new(); time_slider.min_value = 0; time_slider.max_value = anim_len; time_slider.step = 0.01
	time_slider.focus_mode = Control.FOCUS_NONE
	time_slider.value_changed.connect(func(x): if not updating_ui: anim_t = x; _apply_time())
	tv.add_child(time_slider)
	key_strip = Control.new(); key_strip.custom_minimum_size = Vector2(0, 18); key_strip.draw.connect(_draw_keys); tv.add_child(key_strip)
	# channels
	var r3 := HBoxContainer.new(); v.add_child(r3)
	for grp in [["GUN  (cm / degrees)", ["gun_x", "gun_y", "gun_z", "gun_pitch", "gun_yaw", "gun_roll"]],
			["MAGAZINE", ["mag_x", "mag_y", "mag_z", "mag_pitch", "mag_yaw", "mag_roll"]],
			["EXTRA PART (cylinder etc.)", ["ext_x", "ext_y", "ext_z", "ext_pitch", "ext_yaw", "ext_roll"]]]:
		var gv := VBoxContainer.new(); r3.add_child(gv); _hdr(gv, grp[0])
		var gg := GridContainer.new(); gg.columns = 2; gv.add_child(gg)
		for c in grp[1]:
			var l := Label.new(); l.text = CHAN_LABEL[c]; gg.add_child(l)
			var sp := SpinBox.new(); sp.min_value = -360 if ("pitch" in c or "yaw" in c or "roll" in c) else -60; sp.max_value = -sp.min_value
			sp.step = 0.25 if not ("pitch" in c or "yaw" in c or "roll" in c) else 1.0; sp.custom_minimum_size = Vector2(90, 0)
			sp.value_changed.connect(_chan_changed.bind(c)); gg.add_child(sp); chan_ctl[c] = sp
		if grp[1][0] == "mag_x":
			var vis := CheckBox.new(); vis.text = "Magazine visible"; vis.button_pressed = true; vis.focus_mode = Control.FOCUS_NONE
			vis.toggled.connect(func(on): _chan_changed(1.0 if on else 0.0, "mag_visible")); gv.add_child(vis); chan_ctl["mag_visible"] = vis
	var bv := VBoxContainer.new(); r3.add_child(bv); _hdr(bv, "BOLT / SLIDE")
	var bl := Label.new(); bl.text = "Pulled back (0 = closed, 1 = fully back)"; bl.add_theme_font_size_override("font_size", 11); bv.add_child(bl)
	var bs := HSlider.new(); bs.min_value = 0; bs.max_value = 1; bs.step = 0.01; bs.custom_minimum_size = Vector2(200, 0); bs.focus_mode = Control.FOCUS_NONE
	bs.value_changed.connect(_chan_changed.bind("bolt")); bv.add_child(bs); chan_ctl["bolt"] = bs
	var th := HBoxContainer.new(); bv.add_child(th)
	var tl := Label.new(); tl.text = "Travel (cm)"; th.add_child(tl)
	var ts := SpinBox.new(); ts.min_value = 0.5; ts.max_value = 30; ts.step = 0.25; ts.value = bolt_travel
	ts.value_changed.connect(func(x): bolt_travel = x; _apply_pose()); th.add_child(ts); chan_ctl["_travel"] = ts
	var dp := OptionButton.new(); for d in ["Moves back", "Moves forward", "Moves up", "Moves right"]: dp.add_item(d)
	dp.item_selected.connect(func(i): bolt_axis = i; _apply_pose()); bv.add_child(dp); chan_ctl["_axis"] = dp
	# sounds
	var sv := VBoxContainer.new(); sv.size_flags_horizontal = Control.SIZE_EXPAND_FILL; r3.add_child(sv); _hdr(sv, "SOUNDS")
	var sh := HBoxContainer.new(); sv.add_child(sh)
	sound_pick = OptionButton.new(); for snd in SOUNDS: sound_pick.add_item(snd)
	sh.add_child(sound_pick)
	_btn(sh, "Add at this time", _add_event)
	event_list = ItemList.new(); event_list.custom_minimum_size = Vector2(0, 110); sv.add_child(event_list)
	event_list.item_activated.connect(func(i): events.remove_at(i); _refresh_events())
	var eh := Label.new(); eh.text = "Double-click a sound to remove it"; eh.add_theme_font_size_override("font_size", 11); sv.add_child(eh)
	_pose_to_ui()

func _toggle_anim() -> void:
	anim_mode = not anim_mode
	anim_panel.visible = anim_mode
	playing = false; play_btn.text = "Play (Space)"
	if anim_mode:
		ghost.mesh = null; hover_box.mesh = null
		_apply_time()
		_set_status("Reload animator: pick a time, change values (auto-key stores them), press Space to play.  Tab returns to building.")
	else:
		pose = _zero_pose(); _apply_pose()
		_set_status("Back to building.")

func _process(dt: float) -> void:
	if anim_mode and playing:
		var prev := anim_t
		anim_t += dt
		if anim_t >= anim_len: anim_t = 0.0; prev = -1.0
		for e in events:
			if e[0] > prev and e[0] <= anim_t: _set_status("♪ " + e[1] + "  at %.2f s" % e[0])
		_apply_time()

func _play_toggle() -> void:
	playing = not playing
	play_btn.text = "Pause (Space)" if playing else "Play (Space)"
	if playing and anim_t >= anim_len - 0.01: anim_t = 0.0

func _ease(a: float) -> float:
	return a * a * (3.0 - 2.0 * a)

func _pose_at(t: float) -> Dictionary:
	if keys.is_empty(): return _zero_pose()
	if t <= keys[0]["t"]: return keys[0]["p"].duplicate()
	if t >= keys[-1]["t"]: return keys[-1]["p"].duplicate()
	for i in range(keys.size() - 1):
		var a: Dictionary = keys[i]; var b: Dictionary = keys[i + 1]
		if t >= a["t"] and t <= b["t"]:
			var f := _ease((t - a["t"]) / max(b["t"] - a["t"], 1e-4))
			var p := {}
			for c in CHANS:
				var va: float = a["p"].get(c, 0.0); var vb: float = b["p"].get(c, 0.0)
				p[c] = lerp(va, vb, f) if c != "mag_visible" else (va if f < 1.0 else vb)
			return p
	return _zero_pose()

func _apply_time() -> void:
	pose = _pose_at(anim_t)
	_apply_pose()
	_pose_to_ui()

func _pose_to_ui() -> void:
	updating_ui = true
	if time_slider: time_slider.value = anim_t
	if time_label: time_label.text = "%.2f s" % anim_t
	for c in CHANS:
		if not chan_ctl.has(c): continue
		if c == "mag_visible": chan_ctl[c].set_pressed_no_signal(pose[c] > 0.5)
		else: chan_ctl[c].set_value_no_signal(pose[c])
	updating_ui = false
	if key_strip: key_strip.queue_redraw()

func _chan_changed(x: float, c: String) -> void:
	if updating_ui: return
	pose[c] = x
	_apply_pose()
	if auto_key: _set_key()

func _set_key() -> void:
	for k in keys:
		if abs(k["t"] - anim_t) < 0.02:
			k["p"] = pose.duplicate(); dirty_file = true; key_strip.queue_redraw(); return
	keys.append({"t": anim_t, "p": pose.duplicate()})
	keys.sort_custom(func(a, b): return a["t"] < b["t"])
	dirty_file = true
	key_strip.queue_redraw()

func _del_key() -> void:
	for i in keys.size():
		if abs(keys[i]["t"] - anim_t) < 0.02:
			keys.remove_at(i); dirty_file = true; _apply_time(); return

func _step_key(d: int) -> void:
	var best = null
	for k in keys:
		var t: float = k["t"]
		if d > 0 and t > anim_t + 0.005 and (best == null or t < best): best = t
		if d < 0 and t < anim_t - 0.005 and (best == null or t > best): best = t
	if best != null: anim_t = best; _apply_time()

func _anim_clear() -> void:
	keys.clear(); events.clear(); anim_t = 0.0; dirty_file = true; _refresh_events(); _apply_time()

func _add_event() -> void:
	events.append([snappedf(anim_t, 0.01), SOUNDS[sound_pick.selected]])
	events.sort_custom(func(a, b): return a[0] < b[0])
	dirty_file = true
	_refresh_events()

func _refresh_events() -> void:
	if event_list == null: return
	event_list.clear()
	for e in events: event_list.add_item("%.2f s   %s" % [e[0], e[1]])
	if key_strip: key_strip.queue_redraw()

func _draw_keys() -> void:
	var w := key_strip.size.x; var h := key_strip.size.y
	key_strip.draw_rect(Rect2(0, 0, w, h), Color(0, 0, 0, 0.3))
	for k in keys:
		var x: float = k["t"] / anim_len * w
		key_strip.draw_colored_polygon(PackedVector2Array([Vector2(x, 2), Vector2(x + 5, h / 2), Vector2(x, h - 2), Vector2(x - 5, h / 2)]), Color(1, 0.8, 0.2))
	for e in events:
		var x: float = e[0] / anim_len * w
		key_strip.draw_line(Vector2(x, 0), Vector2(x, h), Color(0.4, 0.8, 1.0), 2)
	var xt := anim_t / anim_len * w
	key_strip.draw_line(Vector2(xt, 0), Vector2(xt, h), Color(1, 0.3, 0.3), 2)

# pivots in voxel units: the gun turns about the origin (above the trigger); the magazine about the top-centre of
# its own voxels; the extra part about its own centre (for a cylinder: put the spin on "Spin / swing")
func _part_box(part: int) -> AABB:
	var mn := Vector3(1e9, 1e9, 1e9); var mx := -mn; var any := false
	for k in vox:
		if (vox[k] >> 8) == part:
			mn = mn.min(Vector3(k)); mx = mx.max(Vector3(k) + Vector3.ONE); any = true
	return AABB(mn, mx - mn) if any else AABB()

var _box_cache := {}
func _apply_pose() -> void:
	if pose.is_empty(): return
	var C := 1.0 / VS_CM   # cm -> voxel units
	var gb := Basis.from_euler(Vector3(deg_to_rad(pose["gun_pitch"]), deg_to_rad(pose["gun_yaw"]), deg_to_rad(pose["gun_roll"])))
	gun_root.transform = Transform3D(gb, Vector3(pose["gun_x"], pose["gun_y"], pose["gun_z"]) * C)
	if not anim_mode or not _box_cache.has("v") or _box_cache["v"] != vox.size():
		_box_cache = {"v": vox.size(), "mag": _part_box(1), "ext": _part_box(3)}
	var mb: AABB = _box_cache["mag"]
	var mp := Vector3(mb.position.x + mb.size.x / 2, mb.end.y, mb.position.z + mb.size.z / 2)
	var mbas := Basis.from_euler(Vector3(deg_to_rad(pose["mag_pitch"]), deg_to_rad(pose["mag_yaw"]), deg_to_rad(pose["mag_roll"])))
	part_nodes[1].transform = Transform3D(mbas, Vector3(pose["mag_x"], pose["mag_y"], pose["mag_z"]) * C + mp - mbas * mp)
	part_nodes[1].visible = pose["mag_visible"] > 0.5
	var dirv: Vector3 = [Vector3(0, 0, 1), Vector3(0, 0, -1), Vector3(0, 1, 0), Vector3(1, 0, 0)][bolt_axis]
	part_nodes[2].transform = Transform3D(Basis(), dirv * pose["bolt"] * bolt_travel * C)
	var eb: AABB = _box_cache["ext"]
	var ep := eb.get_center()
	var ebas := Basis.from_euler(Vector3(deg_to_rad(pose["ext_pitch"]), deg_to_rad(pose["ext_yaw"]), deg_to_rad(pose["ext_roll"])))
	part_nodes[3].transform = Transform3D(ebas, Vector3(pose["ext_x"], pose["ext_y"], pose["ext_z"]) * C + ep - ebas * ep)

func _anim_meta() -> Dictionary:
	var ks := []
	for k in keys:
		var p := {}
		for c in CHANS: p[c] = snappedf(k["p"].get(c, 0.0), 0.001)
		ks.append({"t": snappedf(k["t"], 0.001), "p": p})
	return {"length": anim_len, "keys": ks, "sounds": events, "bolt_travel_cm": bolt_travel,
		"bolt_dir": ["back", "forward", "up", "right"][bolt_axis], "ease": "smoothstep"}

func _anim_load(m) -> void:
	keys = []; events = []; anim_t = 0.0; anim_len = 2.5; bolt_travel = 6.0; bolt_axis = 0
	if m is Dictionary:
		anim_len = float(m.get("length", 2.5))
		for k in m.get("keys", []):
			var p := _zero_pose()
			for c in k.get("p", {}): p[c] = float(k["p"][c])
			keys.append({"t": float(k["t"]), "p": p})
		for e in m.get("sounds", []): events.append([float(e[0]), str(e[1])])
		bolt_travel = float(m.get("bolt_travel_cm", 6.0))
		bolt_axis = max(0, ["back", "forward", "up", "right"].find(str(m.get("bolt_dir", "back"))))
	if len_spin:
		len_spin.set_value_no_signal(anim_len); time_slider.max_value = anim_len
		chan_ctl["_travel"].set_value_no_signal(bolt_travel); chan_ctl["_axis"].select(bolt_axis)
	_box_cache = {}
	pose = _zero_pose()
	if gun_root: _apply_pose()
	_refresh_events(); _pose_to_ui()
