extends Node3D
# VoxWar Gun Editor - build first-person gun models voxel by voxel (2.5 mm voxels, same format the game loads).
# Saves go to  Documents/VoxWar Gun Editor/  as .vxf files the game reads directly.

const VS_CM := 0.25                     # one voxel = 2.5 mm
const CH := 16                          # mesh chunk size
const PARTS := ["Body", "Magazine", "Bolt / Slide", "Extra (cylinder etc.)"]
const PAL_RGB := [[0,0,0],[31,31,33],[64,64,66],[48,48,54],[148,82,36],[102,54,26],[184,158,112],[84,94,56],[102,43,33],[153,153,158],[199,153,64],[26,33,46],[255,31,20],[89,255,89],[77,87,51],[92,97,77],[235,235,224],[28,26,23],[158,115,87],[122,33,31],[38,59,117],[184,184,189],[26,26,26],[242,115,26],[122,102,71],[77,97,66],[56,28,13],[102,107,92],[51,48,43],[148,26,20],[133,102,56],[92,92,97]]
const PAL_NAMES := ["", "Black", "Grey", "Polymer", "Wood", "Dark wood", "Tan", "OD green", "Plum", "Steel", "Brass", "Glass", "Red", "Tritium", "Olive", "Grey green", "White", "Glove", "Skin", "Red sleeve", "Blue sleeve", "Chrome", "Rubber", "Orange", "FDE", "AWM green", "Old wood", "Gun green", "Cuff", "Shell red", "Dark brass", "Gunmetal"]
const DIRS := [Vector3i(1,0,0), Vector3i(-1,0,0), Vector3i(0,1,0), Vector3i(0,-1,0), Vector3i(0,0,1), Vector3i(0,0,-1)]
const SHADE := [0.80, 0.80, 1.0, 0.55, 0.68, 0.90]

var PAL := []
var vox := {}                      # Vector3i -> colour | part << 8
var chunk_vox := {}                # chunk Vector3i -> {voxel: true}   (so a chunk rebuild only touches its own voxels)
var vmin := Vector3i(0, 0, 0)
var vmax := Vector3i(-1, -1, -1)
var pending_mouse = null           # mouse moves are handled once per frame
var FACE_V := []
var chunks := {}                   # Vector4i(chunk, part) -> MeshInstance3D
var gun_root: Node3D
var part_nodes := []
var dirty := {}
var mat: StandardMaterial3D
var ghost_mat: StandardMaterial3D
var line_mat: StandardMaterial3D

var tool := "click"
var brush := 4                     # pixel size in voxels (4 = the game guns' 1 cm pixels)
var stick := true                  # shapes stick to the surface they start on
var plane_auto := true             # empty-space plane follows the camera
var drag_surf := false
var box_stage := 0
var box_h := 1
var _grid_axis := -1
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
var sight = null
var gun_name := "my_gun"
var dirty_file := false

var undo_stack := []
var redo_stack := []
var act := {}                      # key -> [old, new] for the action being built

# camera
var cam: Camera3D
var target := Vector3(0, 0, -40)
var yaw := PI / 2 + 0.7
var pitch := 0.45
var dist := 260.0
var ortho := false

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
var sight_mi: MeshInstance3D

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
var brush_spin: SpinBox
var brush_lbl: Label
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
	var Q := [[Vector3(1,0,0), Vector3(1,1,0), Vector3(1,1,1), Vector3(1,0,1)], [Vector3(0,0,1), Vector3(0,1,1), Vector3(0,1,0), Vector3(0,0,0)],
		[Vector3(0,1,0), Vector3(0,1,1), Vector3(1,1,1), Vector3(1,1,0)], [Vector3(0,0,0), Vector3(1,0,0), Vector3(1,0,1), Vector3(0,0,1)],
		[Vector3(1,0,1), Vector3(1,1,1), Vector3(0,1,1), Vector3(0,0,1)], [Vector3(0,0,0), Vector3(0,1,0), Vector3(1,1,0), Vector3(1,0,0)]]
	for q in Q:
		var pv := PackedVector3Array()
		for i in [0, 2, 1, 0, 3, 2]: pv.append(q[i])
		FACE_V.append(pv)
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
	sight_mi = _marker_mesh(Color(0.2, 0.9, 1.0)); gun_root.add_child(sight_mi)
	_build_ui()
	_build_guides()
	_rebuild_grid()
	_update_camera()
	_refresh_files()
	_update_markers()
	_set_status("Ready.  Saves go to: " + save_dir())
	if "--selftest" in OS.get_cmdline_user_args(): _selftest(); return
	if "--shot" in OS.get_cmdline_user_args(): _shot(); return
	if "--rangetest" in OS.get_cmdline_user_args(): _rangetest(); return
	if "--perftest" in OS.get_cmdline_user_args(): _perftest(); return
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

	var tb := _btn(v, "TEST GUN ON THE RANGE  (T)", _enter_test, "Walk around and shoot targets with this gun")
	tb.add_theme_color_override("font_color", Color(1, 0.6, 0.3))
	var ab := _btn(v, "ANIMATE RELOAD  (Tab)", _toggle_anim, "Open the reload animator")
	ab.add_theme_color_override("font_color", Color(0.5, 1, 0.6))
	_hdr(v, "TOOLS")
	var tg := GridContainer.new(); tg.columns = 2; v.add_child(tg)
	for t in [["click", "Click / place (Q)"], ["pencil", "Pencil drag (B)"], ["line", "Line (L)"], ["rect", "Rectangle (R)"],
			["circle", "Circle (C)"], ["box", "Box (O)"],
			["pick", "Eyedropper (I)"], ["muzzle", "Muzzle point (M)"], ["eject", "Shell ejection (J)"], ["sight", "Sight / aim point (V)"]]:
		var b := _btn(tg, t[1], _set_tool.bind(t[0])); b.toggle_mode = true; b.custom_minimum_size = Vector2(130, 0)
		tool_buttons[t[0]] = b
	var mh := HBoxContainer.new(); v.add_child(mh)
	for m in [["add", "Add (A)"], ["erase", "Erase (E)"], ["paint", "Paint (P)"]]:
		var b := _btn(mh, m[1], _set_mode.bind(m[0])); b.toggle_mode = true; mode_buttons[m[0]] = b
	var bh := HBoxContainer.new(); v.add_child(bh)
	var bl := Label.new(); bl.text = "Pixel size ( - / = )"; bh.add_child(bl)
	brush_spin = SpinBox.new(); brush_spin.min_value = 1; brush_spin.max_value = 16; brush_spin.value = brush
	brush_spin.value_changed.connect(func(x): brush = int(x); brush_lbl.text = "= %.1f mm cube" % (brush * VS_CM * 10); _rebuild_grid()); bh.add_child(brush_spin)
	brush_lbl = Label.new(); brush_lbl.text = "= %.1f mm cube" % (brush * VS_CM * 10); bh.add_child(brush_lbl)
	var st_cb := CheckBox.new(); st_cb.text = "Stick shapes to the surface"; st_cb.button_pressed = stick; st_cb.focus_mode = Control.FOCUS_NONE
	st_cb.tooltip_text = "Lines, rectangles and circles drawn on the gun wrap over its surface"; st_cb.toggled.connect(func(on): stick = on); v.add_child(st_cb)
	var fill_cb := CheckBox.new(); fill_cb.text = "Filled shapes / solid box (F2)"; fill_cb.button_pressed = filled; fill_cb.focus_mode = Control.FOCUS_NONE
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
	for p in ["Auto (faces the camera)", "Side  (left/right layer)", "Top  (up/down layer)", "Front  (front/back layer)"]: plane_pick.add_item(p)
	plane_pick.item_selected.connect(func(i): plane_auto = i == 0; plane_axis = max(0, i - 1); _rebuild_grid())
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

	_hdr(v, "TEST SETTINGS (saved with the gun)")
	var tg2 := GridContainer.new(); tg2.columns = 2; v.add_child(tg2)
	for spec in [["mag", "Magazine size", 1, 300, 1], ["rpm", "Fire rate (rounds/min)", 30, 1500, 10], ["damage", "Damage per hit", 1, 200, 1],
			["kick", "Recoil (x1000)", 0, 150, 1], ["ads_fov", "Aim zoom FOV", 5, 75, 1], ["eye_cm", "Eye behind sight (cm, 0 = auto)", 0, 60, 0.5]]:
		var l := Label.new(); l.text = spec[1]; l.add_theme_font_size_override("font_size", 12); tg2.add_child(l)
		var sp := SpinBox.new(); sp.min_value = spec[2]; sp.max_value = spec[3]; sp.step = spec[4]; sp.value = tset[spec[0]]
		sp.value_changed.connect(func(x): tset[spec[0]] = x; dirty_file = true); tg2.add_child(sp); tset_ctl[spec[0]] = sp
	var auto_cb := CheckBox.new(); auto_cb.text = "Full auto (hold to fire)"; auto_cb.button_pressed = tset["auto"]; auto_cb.focus_mode = Control.FOCUS_NONE
	auto_cb.toggled.connect(func(on): tset["auto"] = on); v.add_child(auto_cb); tset_ctl["auto"] = auto_cb
	var ho_cb := CheckBox.new(); ho_cb.text = "Bolt/slide locks back when empty"; ho_cb.button_pressed = tset["hold_open"]; ho_cb.focus_mode = Control.FOCUS_NONE
	ho_cb.toggled.connect(func(on): tset["hold_open"] = on); v.add_child(ho_cb); tset_ctl["hold_open"] = ho_cb
	var sh2 := HBoxContainer.new(); v.add_child(sh2)
	var sl2 := Label.new(); sl2.text = "Shot sound"; sh2.add_child(sl2)
	var snd := OptionButton.new(); for x in ["rifle", "pistol", "heavy"]: snd.add_item(x)
	snd.item_selected.connect(func(i): tset["sound"] = ["rifle", "pistol", "heavy"][i]); sh2.add_child(snd); tset_ctl["sound"] = snd

	_hdr(v, "VIEW")
	var vh := GridContainer.new(); vh.columns = 3; v.add_child(vh)
	_btn(vh, "Side (1)", _view.bind(0)); _btn(vh, "Front (2)", _view.bind(1)); _btn(vh, "Top (3)", _view.bind(2))
	_btn(vh, "3D (4)", _view.bind(3)); _btn(vh, "Frame (F)", _frame); _btn(vh, "Grid (G)", func(): show_grid = not show_grid; _rebuild_grid())
	var help := Label.new(); help.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART; help.add_theme_font_size_override("font_size", 11)
	help.text = "Right-drag: orbit   Middle-drag / Shift+Right-drag: pan   Wheel: zoom\nClick on the gun to build on that face - shapes follow the side you click and wrap over the surface. Click empty space to build on the grid (it turns to face the camera). Box: drag the base, then pull it out with the mouse and click.\nCtrl+Z undo, Ctrl+Y redo, Ctrl+S save.\nRed line = barrel axis. Red cube = muzzle (bullet leaves here). Yellow cube = shell ejection. Blue cube = sight point (where your eye looks when aiming).\n1 small square = 2.5 mm, bright lines every 1 cm and 10 cm."
	v.add_child(help)

	# status bar
	var bar := PanelContainer.new(); bar.anchor_top = 1.0; bar.anchor_bottom = 1.0; bar.anchor_right = 1.0; bar.offset_top = -28; ui.add_child(bar)
	status = Label.new(); bar.add_child(status)
	_set_tool("click"); _set_mode("add"); _set_col(1)
	_build_anim_ui()

func _set_tool(t: String) -> void:
	if box_stage == 1: box_stage = 0; if ghost: ghost.mesh = null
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
		0: yaw = PI / 2; pitch = 0.0; ortho = true
		1: yaw = PI; pitch = 0.0; ortho = true     # looking down the barrel from the muzzle side
		2: yaw = PI / 2; pitch = 1.5699; ortho = true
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
	if test_mode: _test_input(ev); return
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
			if pending_mouse != null: pending_mouse = null; _move(mb.position)
			if mb.pressed: _press(mb.position)
			else: _release(mb.position)
	elif ev is InputEventMouseMotion:
		var mm := ev as InputEventMouseMotion
		if orbiting:
			yaw -= mm.relative.x * 0.008
			pitch = clamp(pitch + mm.relative.y * 0.008, -1.5699, 1.5699)
			if ortho and not (abs(pitch) < 0.001 or abs(abs(pitch) - 1.5699) < 0.01): ortho = false
			_update_camera()
			if plane_auto and _view_axis() != _grid_axis: _rebuild_grid()
		elif panning:
			var s := dist * 0.0021 if not ortho else cam.size / get_viewport().get_visible_rect().size.y
			target += (-cam.global_transform.basis.x * mm.relative.x + cam.global_transform.basis.y * mm.relative.y) * s
			_update_camera()
		else:
			pending_mouse = mm.position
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
		KEY_Q: _set_tool("click")
		KEY_O: _set_tool("box")
		KEY_MINUS: brush_spin.value -= 1
		KEY_EQUAL: brush_spin.value += 1
		KEY_ESCAPE:
			if box_stage == 1 or dragging: box_stage = 0; dragging = false; ghost.mesh = null; _set_status("Cancelled.")
		KEY_B: _set_tool("pencil")
		KEY_L: _set_tool("line")
		KEY_R: _set_tool("rect")
		KEY_C: _set_tool("circle")
		KEY_I: _set_tool("pick")
		KEY_M: _set_tool("muzzle")
		KEY_J: _set_tool("eject")
		KEY_V: _set_tool("sight")
		KEY_T: _enter_test()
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
	if vox.is_empty() or vmax.x < vmin.x: return null
	# jump to where the ray enters the model's bounding box, and stop when it leaves
	var bmin := Vector3(vmin) - Vector3.ONE; var bmax := Vector3(vmax) + Vector3(2, 2, 2)
	var t0 := 0.0; var t1 := 1e9
	for ax in 3:
		if abs(d[ax]) < 1e-9:
			if o[ax] < bmin[ax] or o[ax] > bmax[ax]: return null
		else:
			var ta: float = (bmin[ax] - o[ax]) / d[ax]; var tb: float = (bmax[ax] - o[ax]) / d[ax]
			if ta > tb: var tt := ta; ta = tb; tb = tt
			t0 = max(t0, ta); t1 = min(t1, tb)
	if t0 > t1: return null
	o = o + d * t0
	var steps := int((bmax - bmin).length() * 1.8) + 4
	var p := Vector3i(floor(o.x), floor(o.y), floor(o.z))
	var step := Vector3i(1 if d.x > 0 else -1, 1 if d.y > 0 else -1, 1 if d.z > 0 else -1)
	var tmax := Vector3(INF, INF, INF); var tdel := Vector3(INF, INF, INF)
	for a in 3:
		if abs(d[a]) > 1e-9:
			var nb: float = (p[a] + (1 if d[a] > 0 else 0)) - o[a]
			tmax[a] = nb / d[a]
			tdel[a] = abs(1.0 / d[a])
	var n := Vector3i()
	var a0 := 0
	if abs(d.y) > abs(d[a0]): a0 = 1
	if abs(d.z) > abs(d[a0]): a0 = 2
	n[a0] = -step[a0]
	for i in steps:
		if vox.has(p): return {"cell": p, "n": n}
		var a := 0
		if tmax.y < tmax[a]: a = 1
		if tmax.z < tmax[a]: a = 2
		p[a] += step[a]
		tmax[a] += tdel[a]
		n = Vector3i(); n[a] = -step[a]
	return null

func _fdiv(a: int, n: int) -> int:
	return floori(float(a) / float(n))

func _coarse(c: Vector3i) -> Vector3i:
	return Vector3i(_fdiv(c.x, brush), _fdiv(c.y, brush), _fdiv(c.z, brush))

# intersect the mouse ray with the plane of pixel-layer `layer` (in pixel units) on `axis`; returns a pixel cell
func _plane_cell(o: Vector3, d: Vector3, axis: int, layer: int) -> Variant:
	if abs(d[axis]) < 1e-9: return null
	var t: float = ((layer + 0.5) * brush - o[axis]) / d[axis]
	if t < 0: return null
	var q := o + d * t
	var c := Vector3i(floori(q.x / brush), floori(q.y / brush), floori(q.z / brush)); c[axis] = layer
	return c

func _view_axis() -> int:
	var d := -cam.global_transform.basis.z
	var a := 0
	if abs(d.y) > abs(d[a]): a = 1
	if abs(d.z) > abs(d[a]): a = 2
	return a

func _work_axis() -> int:
	return _view_axis() if plane_auto else plane_axis

func _work_layer(axis: int) -> int:
	# auto plane goes through the middle of what you're looking at (the orbit centre); fixed plane uses the layer box
	var v: int = floori(target[axis]) if plane_auto else plane_layer
	if plane_auto and axis == 0: v = 0
	return _fdiv(v, brush)

# where a click lands, in PIXEL cells (pixel = brush x brush x brush voxels)
func _target(at: Vector2) -> Variant:
	var r := _ray(at)
	var h: Variant = _cast(r[0], r[1])
	if h != null:
		var n: Vector3i = h["n"]
		var axis := 0 if n.x != 0 else (1 if n.y != 0 else 2)
		var sgn: int = n[axis]
		var hb := _coarse(h["cell"])
		var cell: Vector3i = hb if (mode != "add" or tool == "pick") else hb + n
		return {"cell": cell, "axis": axis, "layer": cell[axis], "sign": sgn if mode == "add" else -sgn, "hit": h["cell"], "surf": true}
	var ax := _work_axis()
	var L := _work_layer(ax)
	var c = _plane_cell(r[0], r[1], ax, L)
	if c == null: return null
	var s := -1 if r[1][ax] > 0 else 1
	return {"cell": c, "axis": ax, "layer": L, "sign": s, "hit": null, "surf": false}

# ---- outer surface of every column along the drag axis, built once when a drag starts
var surf_map := {}
var surf_out := 1
func _build_surface_map() -> void:
	surf_map = {}
	var ax := drag_axis; var u := (ax + 1) % 3; var w := (ax + 2) % 3
	surf_out = drag_sign if mode == "add" else -drag_sign            # direction pointing out of the gun
	var bn := brush
	for k in vox:
		var pu: int = k[u]; var pw: int = k[w]; var pa: int = k[ax]
		if bn > 1: pu = _fdiv(pu, bn); pw = _fdiv(pw, bn); pa = _fdiv(pa, bn)
		var key := Vector2i(pu, pw)
		var val: int = pa * surf_out
		var cur = surf_map.get(key)
		if cur == null or val > cur: surf_map[key] = val

func _footprint(a: Vector3i, b: Vector3i, axis: int, shape: String) -> Array:
	var u := (axis + 1) % 3; var w := (axis + 2) % 3
	var flat := []
	match shape:
		"pencil", "click":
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
		"rect", "box":
			var u0: int = min(a[u], b[u]); var u1: int = max(a[u], b[u]); var w0: int = min(a[w], b[w]); var w1: int = max(a[w], b[w])
			for i in range(u0, u1 + 1):
				for j in range(w0, w1 + 1):
					if filled or shape == "box" or i == u0 or i == u1 or j == w0 or j == w1: flat.append([i, j])
		"circle":
			var r := Vector2(b[u] - a[u], b[w] - a[w]).length()
			var ri := int(ceil(r)) + 1
			for i in range(-ri, ri + 1):
				for j in range(-ri, ri + 1):
					var d2 := float(i * i + j * j)
					if d2 <= (r + 0.5) * (r + 0.5) and (filled or d2 >= (r - 0.5) * (r - 0.5)):
						flat.append([a[u] + i, a[w] + j])
	return flat

# shape -> voxel cells.  On a surface, every column of the shape drops onto (or into) the surface under it,
# so lines / rectangles / circles wrap over the gun instead of floating on a flat plane.
func _shape_pixels(a: Vector3i, b: Vector3i, axis: int, shape := "") -> Array:
	if shape == "": shape = tool
	var u := (axis + 1) % 3; var w := (axis + 2) % 3
	var pixels := []
	var flat := _footprint(a, b, axis, shape)
	if shape == "box":
		var u0: int = min(a[u], b[u]); var u1: int = max(a[u], b[u]); var w0: int = min(a[w], b[w]); var w1: int = max(a[w], b[w])
		var hh: int = box_h - (1 if box_h > 0 else -1)
		var l0: int = a[axis]; var l1: int = a[axis] + hh * drag_sign
		var lo: int = min(l0, l1); var hi: int = max(l0, l1)
		for f in flat:
			for L in range(lo, hi + 1):
				if not filled and not (f[0] == u0 or f[0] == u1 or f[1] == w0 or f[1] == w1 or L == lo or L == hi): continue
				var c := Vector3i(); c[u] = f[0]; c[w] = f[1]; c[axis] = L
				pixels.append(c)
	else:
		var use_surf := stick and drag_surf and shape != "click"
		for f in flat:
			var c := Vector3i(); c[u] = f[0]; c[w] = f[1]
			var L: int = a[axis]
			if use_surf:
				var o = surf_map.get(Vector2i(f[0], f[1]))
				if o == null:
					if mode != "add": continue
				else:
					L = o * surf_out + (surf_out if mode == "add" else 0)
			for k in depth:
				var c2 := c; c2[axis] = L + k * drag_sign
				pixels.append(c2)
	if mirror:
		var seen := {}
		for c in pixels: seen[c] = true
		var m := []
		for c in pixels:
			var c2: Vector3i = c; c2.x = -1 - c.x
			if not seen.has(c2): m.append(c2); seen[c2] = true
		pixels.append_array(m)
	return pixels

func _expand(pixels: Array) -> Array:
	if brush == 1: return pixels
	var out := []
	for p in pixels:
		var base: Vector3i = p * brush
		for x in brush:
			for y in brush:
				for z in brush: out.append(base + Vector3i(x, y, z))
	return out

func _shape_cells(a: Vector3i, b: Vector3i, axis: int, shape := "") -> Array:
	return _expand(_shape_pixels(a, b, axis, shape))

func _press(at: Vector2) -> void:
	if anim_mode: return
	if box_stage == 1:
		# second click of the box tool: commit at the current height
		act = {}; _apply(_shape_cells(drag_start, drag_end, drag_axis, "box")); _commit()
		box_stage = 0; ghost.mesh = null
		_set_status("Box placed.")
		return
	var t = _target(at)
	if t == null: return
	var cell: Vector3i = t["cell"]
	match tool:
		"pick":
			if t["hit"] != null:
				var v: int = vox[t["hit"]]
				_set_col(v & 255); cur_part = v >> 8; part_pick.select(cur_part)
			return
		"muzzle", "eject", "sight":
			var vc: Vector3i = (t["hit"] + Vector3i(0, 0, 0)) if t["hit"] != null else cell * brush
			if t["hit"] != null and mode == "add":
				var n := Vector3i(); n[t["axis"]] = t["sign"]; vc = t["hit"] + n
			if tool == "muzzle": muzzle = vc
			elif tool == "eject": eject = vc
			else: sight = vc
			_update_markers(); dirty_file = true
			_set_status({"muzzle": "Muzzle point", "eject": "Shell ejection point", "sight": "Sight point"}[tool] + " set at " + _cm(vc)); return
	dragging = true
	drag_start = cell; drag_end = cell
	drag_axis = t["axis"]; drag_layer = t["layer"]; drag_sign = t["sign"]; drag_surf = t["surf"]
	if drag_surf and stick and tool != "click": _build_surface_map()
	act = {}
	if tool == "pencil" or tool == "click":
		_apply(_shape_cells(cell, cell, drag_axis))
		if tool == "click": dragging = false; _commit()
	else:
		_show_preview()

func _move(at: Vector2) -> void:
	if box_stage == 1:
		# height of the box follows the mouse along the face normal
		var r := _ray(at)
		var nvec := Vector3(); nvec[drag_axis] = drag_sign
		var p0 := (Vector3(drag_start) + Vector3(0.5, 0.5, 0.5)) * brush
		var o: Vector3 = r[0]; var d: Vector3 = r[1]
		var w0 := p0 - o
		var b := nvec.dot(d); var dd := nvec.dot(w0); var e := d.dot(w0)
		var den := 1.0 - b * b
		var tn := 0.0
		if abs(den) > 1e-5: tn = (b * e - dd) / den
		box_h = int(round(tn / brush))
		if box_h == 0: box_h = 1
		_show_preview()
		var u := (drag_axis + 1) % 3; var w := (drag_axis + 2) % 3
		_set_status("Box %.1f x %.1f x %.1f cm  - move the mouse to set the height, click to place, Esc to cancel" % [
			(abs(drag_end[u] - drag_start[u]) + 1) * brush * VS_CM, (abs(drag_end[w] - drag_start[w]) + 1) * brush * VS_CM, abs(box_h) * brush * VS_CM])
		return
	if dragging:
		var r := _ray(at)
		var c = _plane_cell(r[0], r[1], drag_axis, drag_layer)
		if c == null: return
		if tool == "pencil":
			if c != drag_end:
				_apply(_shape_cells(drag_end, c, drag_axis, "line"))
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
		if hover != null: _set_status("Cursor  " + _cm(hover * brush) + "     pixel %.1f mm     voxels: %d" % [brush * VS_CM * 10, vox.size()])
	if plane_auto and not dragging and _view_axis() != _grid_axis: _rebuild_grid()

func _release(_at: Vector2) -> void:
	if not dragging: return
	dragging = false
	if tool == "box":
		box_stage = 1; box_h = 1
		_show_preview()
		_set_status("Now move the mouse to pull the box out, click to place it (Esc cancels)")
		return
	if tool != "pencil":
		_apply(_shape_cells(drag_start, drag_end, drag_axis))
	ghost.mesh = null
	_commit()

func _shape_info() -> String:
	var u := (drag_axis + 1) % 3; var w := (drag_axis + 2) % 3
	var du: int = abs(drag_end[u] - drag_start[u]) + 1; var dw: int = abs(drag_end[w] - drag_start[w]) + 1
	var sz := brush * VS_CM
	match tool:
		"rect", "box": return "%s %.2f x %.2f cm  (%d x %d pixels)" % ["Rectangle" if tool == "rect" else "Box base", du * sz, dw * sz, du, dw]
		"circle":
			var r := Vector2(drag_end[u] - drag_start[u], drag_end[w] - drag_start[w]).length()
			return "Circle diameter %.2f cm  (radius %.1f pixels)" % [(2 * r + 1) * sz, r]
		"line": return "Line %.2f cm" % (Vector2(du, dw).length() * sz)
	return ""

func _cm(c: Vector3i) -> String:
	return "x %.2f  y %.2f  z %.2f cm" % [(c.x + 0.5) * VS_CM, (c.y + 0.5) * VS_CM, (c.z + 0.5) * VS_CM]

# ------------------------------------------------------------------ editing
func _ck(k: Vector3i) -> Vector3i:
	return Vector3i(k.x >> 4, k.y >> 4, k.z >> 4)

func _raw_set(k: Vector3i, v: int) -> void:
	var ck := _ck(k)
	if v == 0:
		vox.erase(k)
		var d = chunk_vox.get(ck)
		if d: d.erase(k)
	else:
		vox[k] = v
		var d = chunk_vox.get(ck)
		if d == null: d = {}; chunk_vox[ck] = d
		d[k] = true
		if vmax.x < vmin.x: vmin = k; vmax = k
		else: vmin = vmin.min(k); vmax = vmax.max(k)
	_mark(k)

func _set_vox(k: Vector3i, v: int) -> void:
	var old: int = vox.get(k, 0)
	if old == v: return
	if not act.has(k): act[k] = [old, v]
	else: act[k][1] = v
	_raw_set(k, v)

func _mark(k: Vector3i) -> void:
	var ck := _ck(k)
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
		_raw_set(k, a[k][0])
	redo_stack.append(a); _flush()

func _redo() -> void:
	if redo_stack.is_empty(): return
	var a: Dictionary = redo_stack.pop_back()
	for k in a:
		_raw_set(k, a[k][1])
	undo_stack.append(a); _flush()

# ------------------------------------------------------------------ meshing
func _flush() -> void:
	for ck in dirty: _build_chunk(ck)
	dirty.clear()

func _build_chunk(ck: Vector3i) -> void:
	var vs := [PackedVector3Array(), PackedVector3Array(), PackedVector3Array(), PackedVector3Array()]
	var cs := [PackedColorArray(), PackedColorArray(), PackedColorArray(), PackedColorArray()]
	var members = chunk_vox.get(ck)
	if members:
		for p in members:
			var v: int = vox[p]
			var part: int = clampi(v >> 8, 0, 3)
			var col: Color = PAL[v & 255]
			if not test_mode:
				if part == 1: col = col.lerp(Color(0.2, 0.35, 1.0), 0.12)
				elif part == 2: col = col.lerp(Color(1.0, 0.3, 0.2), 0.12)
				elif part == 3: col = col.lerp(Color(0.3, 1.0, 0.3), 0.12)
			var pv := Vector3(p)
			var va: PackedVector3Array = vs[part]; var ca: PackedColorArray = cs[part]
			for f in 6:
				var nb: int = vox.get(p + DIRS[f], 0)
				if nb != 0 and (nb >> 8) == part: continue
				var c: Color = col * SHADE[f]; c.a = 1.0
				var fv: PackedVector3Array = FACE_V[f]
				for i in 6:
					va.append(pv + fv[i]); ca.append(c)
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

func _quad(verts: PackedVector3Array, cols: PackedColorArray, p: Vector3, f: int, c: Color, sz := 1.0) -> void:
	var fv: PackedVector3Array = FACE_V[f]
	for i in 6:
		verts.append(p + fv[i] * sz); cols.append(c)

func _rebuild_all() -> void:
	for ck in chunks: chunks[ck].queue_free()
	chunks.clear(); dirty.clear(); chunk_vox.clear()
	vmin = Vector3i(0, 0, 0); vmax = Vector3i(-1, -1, -1)
	for k in vox:
		var ck := _ck(k)
		var d = chunk_vox.get(ck)
		if d == null: d = {}; chunk_vox[ck] = d
		d[k] = true
		dirty[ck] = true
		if vmax.x < vmin.x: vmin = k; vmax = k
		else: vmin = vmin.min(k); vmax = vmax.max(k)
	_flush()

func _show_preview() -> void:
	var px := _shape_pixels(drag_start, drag_end, drag_axis, "box" if box_stage == 1 else "")
	var verts := PackedVector3Array(); var cols := PackedColorArray()
	var c: Color = PAL[cur_col]
	if mode == "erase": c = Color(1, 0.2, 0.2)
	c.a = 0.55
	var set := {}
	for p in px: set[p] = true
	var n := 0
	var bs := float(brush)
	for p in px:
		n += 1
		if n > 60000: break
		var pv := Vector3(p) * bs
		for f in 6:
			if set.has(p + DIRS[f]): continue
			_quad(verts, cols, pv, f, c * SHADE[f] if true else c, bs)
	for i in cols.size(): cols[i].a = 0.55
	if verts.is_empty(): ghost.mesh = null; return
	var arr := []; arr.resize(Mesh.ARRAY_MAX); arr[Mesh.ARRAY_VERTEX] = verts; arr[Mesh.ARRAY_COLOR] = cols
	var am := ArrayMesh.new(); am.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr); am.surface_set_material(0, ghost_mat)
	ghost.mesh = am

func _update_hover() -> void:
	if hover == null: hover_box.mesh = null; return
	var im := ImmediateMesh.new()
	im.surface_begin(Mesh.PRIMITIVE_LINES, line_mat)
	var p := Vector3(hover) * brush
	var corners := []
	for i in 8: corners.append(p + Vector3(i & 1, (i >> 1) & 1, (i >> 2) & 1) * brush)
	for e in [[0,1],[2,3],[4,5],[6,7],[0,2],[1,3],[4,6],[5,7],[0,4],[1,5],[2,6],[3,7]]:
		im.surface_set_color(Color(1, 1, 1)); im.surface_add_vertex(corners[e[0]])
		im.surface_set_color(Color(1, 1, 1)); im.surface_add_vertex(corners[e[1]])
	im.surface_end()
	hover_box.mesh = im

func _rebuild_grid() -> void:
	if not show_grid: grid_mesh.mesh = null; return
	var im := ImmediateMesh.new()
	im.surface_begin(Mesh.PRIMITIVE_LINES, line_mat)
	var a := _work_axis(); var u := (a + 1) % 3; var w := (a + 2) % 3
	_grid_axis = a
	var lo := {0: -64, 1: -280, 2: -520}; var hi := {0: 64, 1: 88, 2: 320}
	var off := (_work_layer(a) + 0.5) * brush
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
	sight_mi.visible = sight != null
	if sight != null: sight_mi.position = Vector3(sight) + Vector3(0.5, 0.5, 0.5)

# ------------------------------------------------------------------ files (.vxf - the game's own format)
func _new_gun() -> void:
	vox.clear(); muzzle = null; eject = null; sight = null; undo_stack.clear(); redo_stack.clear()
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
	if sight != null: meta["sight_point"] = [(sight.x + 0.5) * VS_CM, (sight.y + 0.5) * VS_CM, (sight.z + 0.5) * VS_CM]
	meta["test"] = tset.duplicate()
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
	muzzle = null; eject = null; sight = null
	if meta is Dictionary:
		if meta.has("muzzle"): muzzle = _cell_of(meta["muzzle"])
		if meta.has("eject"): eject = _cell_of(meta["eject"])
		if meta.has("sight_point"): sight = _cell_of(meta["sight_point"])
		elif meta.has("line") and meta.has("rear_z") and str(meta.get("sight", "iron")) != "none":
			sight = _cell_of([0.0, float(meta["line"]), float(meta["rear_z"])])
		if meta.has("test") and meta["test"] is Dictionary:
			for k in meta["test"]: tset[k] = meta["test"][k]
			_tset_to_ui()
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
	# surface + box + pixel size
	_new_gun(); mirror = false; depth = 1; filled = true; mode = "add"; brush = 1
	tool = "rect"; drag_sign = 1; drag_surf = false; act = {}; _apply(_shape_cells(Vector3i(0, 0, 0), Vector3i(0, 9, -9), 0)); _commit()
	var n1 := vox.size()
	drag_surf = true; drag_sign = 1; tool = "line"; drag_axis = 0; _build_surface_map(); act = {}
	_apply(_shape_cells(Vector3i(5, 2, 0), Vector3i(5, 2, -9), 0)); _commit()
	print("plate 100 -> ", n1, "  surface line on it adds 10 at x=1: ", vox.size() - n1, " ", vox.has(Vector3i(1, 2, -5)))
	box_h = 4; act = {}; _apply(_shape_cells(Vector3i(1, 0, 0), Vector3i(1, 2, -2), 0, "box")); _commit()
	print("box 3x3x4 adds (minus overlap) ", vox.size())
	brush = 4; act = {}; drag_surf = false; tool = "click"; _apply(_shape_cells(Vector3i(5, 5, 5), Vector3i(5, 5, 5), 0)); _commit()
	print("pixel size 4 click -> +64: ", vox.has(Vector3i(20, 20, 20)), vox.has(Vector3i(23, 23, 23)))
	brush = 1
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
	if test_mode: _test_process(dt); return
	if pending_mouse != null:
		var pm: Vector2 = pending_mouse
		pending_mouse = null
		_move(pm)
	if anim_mode and playing:
		var prev := anim_t
		anim_t += dt
		if anim_t >= anim_len: anim_t = 0.0; prev = -1.0
		for e in events:
			if e[0] > prev and e[0] <= anim_t: _set_status("♪ " + e[1] + "  at %.2f s" % e[0]); _snd(e[1])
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
	if not _box_cache.has("v") or _box_cache["v"] != vox.size():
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


# ================================================================== test range
# Same first-person movement as the game: WASD, Shift+W sprint, C / Ctrl crouch, Space jump, right mouse aim,
# 1.62 m eye height, 4.1 m/s base speed, gravity 14, jump 6 m/s, same mouse sensitivity and FOV.
var tset := {"mag": 30, "rpm": 700, "damage": 25, "kick": 11, "ads_fov": 55, "eye_cm": 0, "auto": true, "hold_open": true, "sound": "rifle"}
var tset_ctl := {}
var snd_cache := {}
var snd_pool := []
var test_mode := false
var test_world: Node3D
var player: CharacterBody3D
var pcam: Camera3D
var vm_node: Node3D
var t_yaw := 0.0
var t_pitch := 0.0
var t_crouch_tog := false
var t_crouch := 0.0
var t_ads := false
var t_ads_amt := 0.0
var t_run_amt := 0.0
var t_fire_held := false
var t_click := false
var t_ammo := 30
var t_cool := 0.0
var t_reload := -1.0
var t_bob := 0.0
var t_kick := 0.0
var t_bolt := 1.0
var t_sway := Vector2()
var t_hits := 0
var t_shots := 0
var t_hud: Control
var t_ammo_lbl: Label
var t_info_lbl: Label
var t_hitmark: Control
var t_hitmark_t := 0.0
var t_cross: Control
var targets := []
var casings_t := []
var holes := []
var flash_light: OmniLight3D
var flash_mesh: MeshInstance3D
var flash_t := 0.0
var t_env_saved := {}
var t_sight_m := Vector3()
var t_hip := Vector3()
var t_eye := 0.08
var t_len_m := 0.5

func _tset_to_ui() -> void:
	for k in tset_ctl:
		var c = tset_ctl[k]
		if c is SpinBox: c.set_value_no_signal(tset[k])
		elif c is CheckBox: c.set_pressed_no_signal(tset[k])
		elif c is OptionButton: c.select(max(0, ["rifle", "pistol", "heavy"].find(tset[k])))

func _snd(name: String, vol_db := -4.0, pitch := 1.0) -> void:
	var st: AudioStream = snd_cache.get(name)
	if st == null:
		for cand in ["res://sounds/%s.wav" % name, "res://sounds/%s_%d.wav" % [name, randi() % 3]]:
			if ResourceLoader.exists(cand): st = load(cand); break
		if st == null: return
		if not name.begins_with("shot"): pass
		snd_cache[name] = st
	# pick a random variant for the reload sounds each time
	if ResourceLoader.exists("res://sounds/%s_0.wav" % name):
		st = load("res://sounds/%s_%d.wav" % [name, randi() % 3])
	if snd_pool.is_empty():
		for i in 12:
			var p := AudioStreamPlayer.new(); add_child(p); snd_pool.append(p)
	var pl: AudioStreamPlayer = snd_pool.pop_front(); snd_pool.append(pl)
	pl.stream = st; pl.volume_db = vol_db; pl.pitch_scale = pitch * randf_range(0.96, 1.04); pl.play()

func _mat(c: Color, rough := 0.9) -> StandardMaterial3D:
	var m := StandardMaterial3D.new(); m.albedo_color = c; m.roughness = rough; return m

func _box(parent: Node3D, size: Vector3, pos: Vector3, col: Color, solid := true) -> StaticBody3D:
	var b := StaticBody3D.new(); b.position = pos; parent.add_child(b)
	var mi := MeshInstance3D.new(); var bm := BoxMesh.new(); bm.size = size; bm.material = _mat(col); mi.mesh = bm; b.add_child(mi)
	if solid:
		var cs := CollisionShape3D.new(); var sh := BoxShape3D.new(); sh.size = size; cs.shape = sh; b.add_child(cs)
	return b

func _build_range() -> void:
	test_world = Node3D.new(); add_child(test_world)
	var sun := DirectionalLight3D.new(); sun.rotation = Vector3(deg_to_rad(-50), deg_to_rad(-30), 0); sun.shadow_enabled = true
	sun.light_energy = 1.1; test_world.add_child(sun)
	# ground with a 1 m checker
	var img := Image.create(2, 2, false, Image.FORMAT_RGB8)
	img.set_pixel(0, 0, Color(0.42, 0.47, 0.36)); img.set_pixel(1, 1, Color(0.42, 0.47, 0.36))
	img.set_pixel(1, 0, Color(0.38, 0.43, 0.33)); img.set_pixel(0, 1, Color(0.38, 0.43, 0.33))
	var tex := ImageTexture.create_from_image(img)
	var gm := _mat(Color.WHITE); gm.albedo_texture = tex; gm.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST; gm.uv1_scale = Vector3(150, 150, 1)
	var g := StaticBody3D.new(); test_world.add_child(g)
	var gmi := MeshInstance3D.new(); var pm := PlaneMesh.new(); pm.size = Vector2(300, 300); pm.material = gm; gmi.mesh = pm; g.add_child(gmi)
	var gcs := CollisionShape3D.new(); var gsh := BoxShape3D.new(); gsh.size = Vector3(300, 2, 300); gcs.shape = gsh; gcs.position = Vector3(0, -1, 0); g.add_child(gcs)
	# shooting bench, berm, cover
	_box(test_world, Vector3(2.4, 0.9, 0.7), Vector3(0, 0.45, -1.2), Color(0.45, 0.33, 0.2))
	_box(test_world, Vector3(70, 6, 3), Vector3(0, 3, -125), Color(0.45, 0.38, 0.28))
	for i in 9:
		var x: float = -12.0 + (i % 3) * 12.0 + randf_range(-2, 2); var z: float = -14.0 - floor(i / 3.0) * 22.0
		_box(test_world, Vector3(1.2, 1.2, 1.2), Vector3(x + 5, 0.6, z), Color(0.5, 0.37, 0.22))
	_box(test_world, Vector3(6, 1.1, 0.4), Vector3(-9, 0.55, -30), Color(0.55, 0.55, 0.55))
	_box(test_world, Vector3(0.4, 2.6, 8), Vector3(14, 1.3, -20), Color(0.55, 0.55, 0.55))
	_box(test_world, Vector3(5, 3, 5), Vector3(-16, 1.5, -8), Color(0.6, 0.58, 0.52))
	_box(test_world, Vector3(5, 0.3, 5), Vector3(-16, 3.15, -8), Color(0.4, 0.38, 0.35))
	for st in [[-14, 0.5, -3.5], [-15, 1.0, -4.2], [-16, 1.5, -4.9], [-17, 2.0, -5.6], [-18, 2.5, -6.3]]:
		_box(test_world, Vector3(1.5, 0.5, 0.7), Vector3(st[0] + 2, st[1] - 0.25, st[2]), Color(0.5, 0.5, 0.5))
	# targets: people at 10..100 m, steel plates
	targets.clear()
	var dists := [[10, -4.0], [15, 3.0], [25, -2.5], [35, 4.5], [50, 0.0], [75, -6.0], [100, 3.0]]
	var k := 0
	for d in dists:
		_add_target(Vector3(d[1], 0, -d[0]), Color(0.75, 0.15, 0.12) if k % 2 == 0 else Color(0.15, 0.25, 0.75), d[0])
		k += 1
	for p in [[-7.0, 20.0], [7.0, 45.0], [-3.0, 65.0]]:
		_add_plate(Vector3(p[0], 0, -p[1]), p[1])
	# muzzle flash
	flash_light = OmniLight3D.new(); flash_light.light_color = Color(1, 0.75, 0.4); flash_light.omni_range = 4; flash_light.light_energy = 0
	test_world.add_child(flash_light)
	flash_mesh = MeshInstance3D.new(); var fq := QuadMesh.new(); fq.size = Vector2(0.09, 0.09)
	var fm := StandardMaterial3D.new(); fm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED; fm.albedo_color = Color(1, 0.8, 0.35)
	fm.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED; fm.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA; fq.material = fm
	flash_mesh.mesh = fq; flash_mesh.visible = false; test_world.add_child(flash_mesh)

func _add_target(pos: Vector3, col: Color, d: float) -> void:
	var root := Node3D.new(); root.position = pos; test_world.add_child(root)
	var idx := targets.size()
	for part in [["legs", Vector3(0.36, 0.86, 0.2), 0.43, col.darkened(0.3)], ["torso", Vector3(0.48, 0.62, 0.24), 1.17, col],
			["head", Vector3(0.22, 0.25, 0.22), 1.62, Color(0.85, 0.7, 0.55)]]:
		var b := _box(root, part[1], Vector3(0, part[2], 0), part[3])
		b.set_meta("target", idx); b.set_meta("zone", part[0])
	_box(root, Vector3(0.7, 0.04, 0.5), Vector3(0, 0.02, 0), Color(0.3, 0.3, 0.3), false)
	var lab := Label3D.new(); lab.text = "%d m" % d; lab.position = Vector3(0, 2.15, 0); lab.font_size = 64; lab.pixel_size = 0.004 * max(1.0, d / 20.0)
	lab.billboard = BaseMaterial3D.BILLBOARD_ENABLED; root.add_child(lab)
	targets.append({"root": root, "hp": 100.0, "down": -1.0, "plate": false, "ang": 0.0})

func _add_plate(pos: Vector3, d: float) -> void:
	var root := Node3D.new(); root.position = pos; test_world.add_child(root)
	_box(root, Vector3(0.06, 1.0, 0.06), Vector3(0, 0.5, 0.05), Color(0.3, 0.3, 0.3), false)
	var pivot := Node3D.new(); pivot.position = Vector3(0, 1.0, 0); root.add_child(pivot)
	var b := _box(pivot, Vector3(0.4, 0.4, 0.03), Vector3(0, 0.2, 0), Color(0.8, 0.8, 0.82))
	b.set_meta("target", targets.size()); b.set_meta("zone", "steel")
	var lab := Label3D.new(); lab.text = "%d m steel" % d; lab.position = Vector3(0, 1.75, 0); lab.font_size = 64; lab.pixel_size = 0.004 * max(1.0, d / 20.0)
	lab.billboard = BaseMaterial3D.BILLBOARD_ENABLED; root.add_child(lab)
	targets.append({"root": pivot, "hp": 1e9, "down": -1.0, "plate": true, "ang": 0.0, "angv": 0.0})

func _build_hud() -> void:
	var layer := CanvasLayer.new(); test_world.add_child(layer)
	t_hud = Control.new(); t_hud.set_anchors_preset(Control.PRESET_FULL_RECT); t_hud.mouse_filter = Control.MOUSE_FILTER_IGNORE; layer.add_child(t_hud)
	t_cross = Control.new(); t_cross.set_anchors_preset(Control.PRESET_CENTER); t_hud.add_child(t_cross)
	for r in [Rect2(-1, 6, 2, 8), Rect2(-1, -14, 2, 8), Rect2(6, -1, 8, 2), Rect2(-14, -1, 8, 2)]:
		var c := ColorRect.new(); c.color = Color(1, 1, 1, 0.85); c.position = r.position; c.size = r.size; t_cross.add_child(c)
	t_hitmark = Control.new(); t_hitmark.set_anchors_preset(Control.PRESET_CENTER); t_hud.add_child(t_hitmark); t_hitmark.visible = false
	for a in [45, 135, 225, 315]:
		var c := ColorRect.new(); c.color = Color(1, 0.2, 0.2); c.size = Vector2(10, 2); c.pivot_offset = Vector2(-7, 1); c.position = Vector2(7, -1)
		c.rotation = deg_to_rad(a); t_hitmark.add_child(c)
	t_ammo_lbl = Label.new(); t_ammo_lbl.anchor_left = 1; t_ammo_lbl.anchor_right = 1; t_ammo_lbl.anchor_top = 1; t_ammo_lbl.anchor_bottom = 1
	t_ammo_lbl.offset_left = -260; t_ammo_lbl.offset_top = -70; t_ammo_lbl.add_theme_font_size_override("font_size", 34)
	t_ammo_lbl.add_theme_color_override("font_outline_color", Color.BLACK); t_ammo_lbl.add_theme_constant_override("outline_size", 6); t_hud.add_child(t_ammo_lbl)
	t_info_lbl = Label.new(); t_info_lbl.position = Vector2(14, 10); t_info_lbl.add_theme_font_size_override("font_size", 16)
	t_info_lbl.add_theme_color_override("font_outline_color", Color.BLACK); t_info_lbl.add_theme_constant_override("outline_size", 5); t_hud.add_child(t_info_lbl)
	var hint := Label.new(); hint.anchor_top = 1; hint.anchor_bottom = 1; hint.offset_top = -34; hint.position.x = 14
	hint.text = "WASD move   SHIFT+W sprint   C / CTRL crouch   SPACE jump   LMB fire   RMB aim   R reload   ESC back to the editor"
	hint.add_theme_color_override("font_outline_color", Color.BLACK); hint.add_theme_constant_override("outline_size", 5); t_hud.add_child(hint)

func _enter_test() -> void:
	if vox.is_empty(): _set_status("Build a gun first (or load one), then test it."); return
	if anim_mode: _toggle_anim()
	test_mode = true
	ui.visible = false
	_build_range(); _build_hud()
	player = CharacterBody3D.new(); player.position = Vector3(0, 0.05, 0.5); test_world.add_child(player)
	var cs := CollisionShape3D.new(); var cap := CapsuleShape3D.new(); cap.radius = 0.3; cap.height = 1.8; cs.shape = cap; cs.position = Vector3(0, 0.9, 0); player.add_child(cs)
	player.floor_snap_length = 0.35; player.floor_max_angle = deg_to_rad(50)
	pcam = Camera3D.new(); pcam.near = 0.03; pcam.far = 1500; pcam.fov = 75; player.add_child(pcam); pcam.current = true
	vm_node = Node3D.new(); vm_node.scale = Vector3.ONE * (VS_CM / 100.0); pcam.add_child(vm_node)
	gun_root.reparent(vm_node, false)
	muzzle_mi.visible = false; eject_mi.visible = false; sight_mi.visible = false
	grid_mesh.visible = false; guide_mesh.visible = false; hover_box.visible = false; ghost.visible = false
	var env: Environment = get_node("WorldEnvironment").environment if has_node("WorldEnvironment") else null
	for c in get_children():
		if c is WorldEnvironment:
			env = c.environment
	if env:
		t_env_saved = {"bg": env.background_color}
		env.background_color = Color(0.55, 0.7, 0.9)
		env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR; env.ambient_light_color = Color(0.6, 0.62, 0.68); env.ambient_light_energy = 0.6
	# the gun uses unshaded colours; give it the range's light
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_PER_PIXEL
	_box_cache = {}
	_rebuild_all()                       # without the part tints
	# gun size, sight point and hip position
	var mn := Vector3(1e9, 1e9, 1e9); var mx := -mn
	for k in vox: mn = mn.min(Vector3(k)); mx = mx.max(Vector3(k) + Vector3.ONE)
	t_len_m = (mx.z - mn.z) * VS_CM / 100.0
	var sp: Vector3
	if sight != null: sp = Vector3(sight) + Vector3(0.5, 0.5, 0.5)
	else:
		var best := -1e9; var bz := mx.z - 4
		var zmid := (mn.z + mx.z) * 0.5
		for k in vox:
			if abs(k.x + 0.5) <= 2.0 and k.z > zmid and k.y + 1 > best: best = k.y + 1; bz = k.z
		sp = Vector3(0, best + 0.4, bz)
	t_sight_m = sp * (VS_CM / 100.0)
	var pistol := t_len_m < 0.36
	t_eye = (tset["eye_cm"] / 100.0) if tset["eye_cm"] > 0 else (0.30 if pistol else 0.075)
	t_hip = Vector3(0.10, -0.115, -0.36) if pistol else Vector3(0.115, -0.13, -0.24)
	t_ammo = int(tset["mag"]); t_reload = -1.0; t_bolt = 1.0; t_shots = 0; t_hits = 0
	t_yaw = 0.0; t_pitch = 0.0; t_crouch_tog = false; t_ads = false; t_ads_amt = 0.0
	pose = _zero_pose(); _apply_pose()
	Input.mouse_mode = Input.MOUSE_MODE_CAPTURED

func _exit_test() -> void:
	test_mode = false
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	gun_root.reparent(self, false)
	gun_root.transform = Transform3D()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	for c in get_children():
		if c is WorldEnvironment and t_env_saved.has("bg"):
			c.environment.background_color = t_env_saved["bg"]; c.environment.ambient_light_source = Environment.AMBIENT_SOURCE_BG
	test_world.queue_free(); test_world = null
	casings_t.clear(); holes.clear(); targets.clear()
	cam.current = true
	ui.visible = true
	grid_mesh.visible = true; guide_mesh.visible = true; hover_box.visible = true; ghost.visible = true
	pose = _zero_pose(); _apply_pose(); _update_markers(); _rebuild_all()
	_set_status("Back in the editor.  Last test: %d shots, %d hits." % [t_shots, t_hits])

func _test_input(ev: InputEvent) -> void:
	if ev is InputEventMouseMotion and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
		var sens: float = 0.0024 * clampf(pcam.fov / 75.0, 0.12, 1.0)
		t_yaw -= ev.relative.x * sens
		t_pitch = clamp(t_pitch - ev.relative.y * sens, -1.45, 1.45)
		t_sway += ev.relative * 0.00004
	elif ev is InputEventMouseButton:
		if Input.mouse_mode != Input.MOUSE_MODE_CAPTURED and ev.pressed: Input.mouse_mode = Input.MOUSE_MODE_CAPTURED; return
		if ev.button_index == MOUSE_BUTTON_LEFT:
			t_fire_held = ev.pressed
			if ev.pressed: t_click = true
		elif ev.button_index == MOUSE_BUTTON_RIGHT:
			t_ads = ev.pressed
	elif ev is InputEventKey and ev.pressed and not ev.echo:
		match ev.keycode:
			KEY_ESCAPE: _exit_test()
			KEY_C: t_crouch_tog = not t_crouch_tog
			KEY_R: _start_reload()
			KEY_SPACE:
				if player.is_on_floor() and not _crouched(): player.velocity.y = 6.0

func _crouched() -> bool:
	return t_crouch_tog or Input.is_key_pressed(KEY_CTRL)

func _physics_process(dt: float) -> void:
	if not test_mode or player == null: return
	var f := Vector3(-sin(t_yaw), 0, -cos(t_yaw)); var r := Vector3(cos(t_yaw), 0, -sin(t_yaw))
	var mv := Vector3()
	if Input.is_key_pressed(KEY_W): mv += f
	if Input.is_key_pressed(KEY_S): mv -= f
	if Input.is_key_pressed(KEY_D): mv += r
	if Input.is_key_pressed(KEY_A): mv -= r
	if Input.is_key_pressed(KEY_SHIFT) and Input.is_key_pressed(KEY_W) and not Input.is_key_pressed(KEY_CTRL): t_crouch_tog = false
	var crouched := _crouched()
	var run := Input.is_key_pressed(KEY_SHIFT) and Input.is_key_pressed(KEY_W) and not t_ads and not crouched
	var spd := 4.1 * (1.45 if run else 0.85) * (0.5 if crouched else 1.0) * (0.6 if t_ads else 1.0)
	var hv := mv.normalized() * spd if mv.length_squared() > 1e-4 else Vector3()
	player.velocity.x = hv.x; player.velocity.z = hv.z
	if not player.is_on_floor(): player.velocity.y -= 14.0 * dt
	player.move_and_slide()
	if player.position.y < -20: player.position = Vector3(0, 0.1, 0.5); player.velocity = Vector3()
	var moving := hv.length_squared() > 0.01 and player.is_on_floor()
	if moving: t_bob += dt * 9.0 * (1.3 if run else 1.0)
	t_run_amt = move_toward(t_run_amt, 1.0 if run and moving else 0.0, dt * 5)
	t_crouch += ((1.0 if crouched else 0.0) - t_crouch) * min(1.0, dt * 10)

func _test_process(dt: float) -> void:
	if player == null: return
	var moving := Vector2(player.velocity.x, player.velocity.z).length() > 0.1 and player.is_on_floor()
	t_ads_amt = move_toward(t_ads_amt, 1.0 if (t_ads and t_reload < 0 and t_run_amt < 0.5) else 0.0, dt * 6.0)
	# camera
	var eye := 1.62 - 0.34 * t_crouch
	var mvb := 1.0 if moving else 0.0
	pcam.position = Vector3(0, eye + sin(t_bob * 2) * 0.025 * mvb * (0.3 if t_ads else 1.0), 0)
	pcam.basis = Basis(Vector3.UP, t_yaw) * Basis(Vector3.RIGHT, t_pitch)
	var fov := lerpf(75.0, float(tset["ads_fov"]), _ease(t_ads_amt))
	pcam.fov += (fov - pcam.fov) * min(1.0, dt * 14)
	# firing
	t_cool -= dt
	var want := t_fire_held if tset["auto"] else t_click
	t_click = false
	if want and t_reload < 0 and t_run_amt < 0.5:
		if t_ammo > 0 and t_cool <= 0: _fire()
		elif t_ammo <= 0 and t_cool <= 0:
			_snd("dry", -6); t_cool = 0.25
			if tset["auto"]: t_fire_held = false
	# reload playback
	if t_reload >= 0:
		var prev := t_reload
		t_reload += dt
		var L := _reload_len()
		for e in _reload_events():
			if e[0] > prev and e[0] <= t_reload: _snd(e[1])
		if t_reload >= L:
			t_reload = -1.0; t_ammo = int(tset["mag"]); t_bolt = 1.0
			pose = _zero_pose()
		else:
			pose = _reload_pose(t_reload)
	else:
		pose = _zero_pose()
	# bolt/slide: per-shot cycle, held back when empty
	t_bolt = min(t_bolt + dt / 0.075, 1.0)
	var cyc := 0.0
	if t_bolt < 1.0: cyc = sin(t_bolt * PI)
	if t_ammo <= 0 and tset["hold_open"] and t_reload < 0 and t_bolt >= 0.5: cyc = 1.0
	pose["bolt"] = max(pose["bolt"], cyc)
	_apply_pose()
	# viewmodel placement: hip <-> aimed (the sight point lands on the centre of the view), sway, bob, sprint, kick
	t_kick = move_toward(t_kick, 0.0, dt * 9.0)
	t_sway = t_sway.lerp(Vector2.ZERO, min(1.0, dt * 8))
	var ads_pos := Vector3(0, 0, -t_eye) - t_sight_m
	var a := _ease(t_ads_amt)
	var p := t_hip.lerp(ads_pos, a)
	var bob := Vector3(sin(t_bob) * 0.012, -abs(cos(t_bob)) * 0.012, 0) * mvb * (1.0 - 0.7 * a)
	p += bob + Vector3(-t_sway.x, t_sway.y, 0) * (1.0 - 0.8 * a) + Vector3(0, 0.002, 0.03) * t_kick
	p += Vector3(-0.03, -0.04, 0.04) * t_run_amt
	vm_node.position = p
	vm_node.rotation = Vector3(-0.35 * t_run_amt + 0.05 * t_kick, 0.55 * t_run_amt, 0.1 * t_run_amt)
	# flash
	flash_t -= dt
	flash_light.light_energy = 3.0 if flash_t > 0 else 0.0
	flash_mesh.visible = flash_t > 0
	if muzzle != null and flash_t > 0:
		var mw := gun_root.global_transform * (Vector3(muzzle) + Vector3(0.5, 0.5, 0.5) - Vector3(0, 0, 4))
		flash_light.global_position = mw; flash_mesh.global_position = mw
	_update_casings(dt)
	_update_targets(dt)
	t_hitmark_t -= dt; t_hitmark.visible = t_hitmark_t > 0
	t_cross.visible = t_ads_amt < 0.3
	t_ammo_lbl.text = ("RELOADING" if t_reload >= 0 else "%d / %d" % [t_ammo, int(tset["mag"])])
	t_info_lbl.text = "%s   |   shots %d   hits %d   |   %s" % [_clean_name(), t_shots, t_hits, ("CROUCHED" if _crouched() else "")]

func _reload_len() -> float:
	return anim_len if not keys.is_empty() else 2.2

func _reload_events() -> Array:
	if not keys.is_empty() or not events.is_empty(): return events
	return [[0.35, "mag_out"], [1.35, "mag_in"], [1.5, "mag_slap"]]

func _reload_pose(t: float) -> Dictionary:
	if not keys.is_empty(): return _pose_at(t)
	# built-in placeholder until you animate one: tilt, mag out and down, new mag back in
	var p := _zero_pose()
	var tilt := clampf(t / 0.3, 0, 1) * clampf((2.2 - t) / 0.4, 0, 1)
	p["gun_roll"] = -18.0 * _ease(tilt); p["gun_pitch"] = 8.0 * _ease(tilt); p["gun_y"] = -2.0 * _ease(tilt)
	var out := clampf((t - 0.3) / 0.35, 0, 1); var back := clampf((t - 0.95) / 0.45, 0, 1)
	p["mag_y"] = -25.0 * _ease(out) * (1.0 - _ease(back))
	p["mag_visible"] = 0.0 if (t > 0.7 and t < 0.95) else 1.0
	return p

func _start_reload() -> void:
	if t_reload >= 0 or t_ammo >= int(tset["mag"]): return
	t_reload = 0.0

func _fire() -> void:
	t_ammo -= 1; t_shots += 1
	t_cool = 60.0 / max(float(tset["rpm"]), 1.0)
	t_bolt = 0.0; t_kick = 1.0; flash_t = 0.045
	_snd("shot_" + str(tset["sound"]), -2.0)
	var k := float(tset["kick"]) / 1000.0 * (0.65 if t_ads else 1.0) * (0.7 if _crouched() else 1.0)
	t_pitch = min(t_pitch + k, 1.45); t_yaw += randf_range(-0.35, 0.35) * k
	# hitscan from the eye (with a little spread when not aiming)
	var spread := lerpf(0.012, 0.0008, t_ads_amt) * (1.6 if Vector2(player.velocity.x, player.velocity.z).length() > 0.5 else 1.0)
	var dir := -pcam.global_transform.basis.z
	dir = (dir + pcam.global_transform.basis.x * randf_range(-spread, spread) + pcam.global_transform.basis.y * randf_range(-spread, spread)).normalized()
	var from := pcam.global_position
	var q := PhysicsRayQueryParameters3D.create(from, from + dir * 1200.0)
	q.exclude = [player.get_rid()]
	var hit := get_world_3d().direct_space_state.intersect_ray(q)
	if not hit.is_empty():
		var col: Object = hit["collider"]
		if col.has_meta("target"):
			var tg: Dictionary = targets[col.get_meta("target")]
			var zone: String = col.get_meta("zone")
			t_hits += 1; t_hitmark_t = 0.12
			if zone == "steel":
				tg["angv"] = tg.get("angv", 0.0) + 9.0; _snd("steel", -6)
			elif tg["down"] < 0:
				tg["hp"] -= float(tset["damage"]) * (2.0 if zone == "head" else (0.75 if zone == "legs" else 1.0))
				_snd("hit", -10)
				if tg["hp"] <= 0: tg["down"] = 0.0
		_hole(hit["position"], hit["normal"], hit["collider"])
	# spent case
	if eject != null: _spawn_case()

func _hole(p: Vector3, n: Vector3, parent: Object) -> void:
	var mi := MeshInstance3D.new(); var qm := QuadMesh.new(); qm.size = Vector2(0.03, 0.03)
	var m := StandardMaterial3D.new(); m.albedo_color = Color(0.05, 0.05, 0.05); m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED; qm.material = m
	mi.mesh = qm
	(parent as Node3D).add_child(mi)
	mi.global_position = p + n * 0.004
	if abs(n.dot(Vector3.UP)) > 0.99: mi.global_basis = Basis(Vector3.RIGHT, -PI / 2)
	else: mi.look_at(p + n, Vector3.UP); mi.rotate_object_local(Vector3.UP, PI)
	holes.append(mi)
	if holes.size() > 250:
		var o = holes.pop_front()
		if is_instance_valid(o): o.queue_free()

func _spawn_case() -> void:
	var small: bool = tset["sound"] == "pistol"
	var mi := MeshInstance3D.new(); var cm := CylinderMesh.new()
	cm.top_radius = 0.0045 if small else 0.0055; cm.bottom_radius = cm.top_radius; cm.height = 0.02 if small else 0.045
	cm.material = _mat(Color(0.85, 0.65, 0.25), 0.35); cm.radial_segments = 8; cm.rings = 1
	mi.mesh = cm; test_world.add_child(mi)
	var gb := gun_root.global_transform
	mi.global_position = gb * (Vector3(eject) + Vector3(0.5, 0.5, 0.5))
	var side := 1.0 if eject.x >= 0 else -1.0
	var v := gb.basis.orthonormalized() * Vector3(side * randf_range(2.2, 3.4), randf_range(1.2, 2.2), randf_range(0.0, 0.8))
	v += player.velocity
	casings_t.append({"n": mi, "v": v, "w": Vector3(randf_range(-20, 20), randf_range(-20, 20), randf_range(-20, 20)), "life": 5.0, "tinked": false})

func _update_casings(dt: float) -> void:
	for c in casings_t.duplicate():
		var n: MeshInstance3D = c["n"]
		c["life"] -= dt
		if c["life"] <= 0:
			n.queue_free(); casings_t.erase(c); continue
		c["v"].y -= 9.8 * dt
		n.global_position += c["v"] * dt
		n.rotate_x(c["w"].x * dt); n.rotate_y(c["w"].y * dt)
		if n.global_position.y < 0.006 and c["v"].y < 0:
			n.global_position.y = 0.006
			if not c["tinked"]: _snd("tink", -14); c["tinked"] = true
			c["v"] = Vector3(c["v"].x * 0.45, -c["v"].y * 0.3, c["v"].z * 0.45); c["w"] *= 0.5
			if abs(c["v"].y) < 0.3: c["v"] = Vector3(c["v"].x * 0.8, 0, c["v"].z * 0.8); c["w"] = Vector3()

func _update_targets(dt: float) -> void:
	for tg in targets:
		var root: Node3D = tg["root"]
		if tg["plate"]:
			tg["angv"] = tg.get("angv", 0.0) - tg["ang"] * 60.0 * dt - tg.get("angv", 0.0) * 3.0 * dt
			tg["ang"] += tg["angv"] * dt
			root.rotation.x = -tg["ang"] * 0.12
			continue
		if tg["down"] >= 0:
			tg["down"] += dt
			var fall := clampf(tg["down"] / 0.3, 0, 1)
			var rise := clampf((tg["down"] - 3.0) / 0.4, 0, 1)
			root.rotation.x = -PI / 2 * _ease(fall) * (1.0 - _ease(rise))
			if tg["down"] > 3.4: tg["down"] = -1.0; tg["hp"] = 100.0; root.rotation.x = 0


func _rangetest() -> void:
	_read_vxf("res://examples/m4.vxf")
	_enter_test()
	for i in 20: await get_tree().physics_frame
	print("player y after settle ", player.position.y, " on floor ", player.is_on_floor(), " eject ", eject, " muzzle ", muzzle)
	t_fire_held = true
	for i in 90: await get_tree().process_frame
	t_fire_held = false
	print("shots ", t_shots, " hits ", t_hits, " ammo ", t_ammo, " casings ", casings_t.size(), " holes ", holes.size())
	_start_reload()
	var t0 := Time.get_ticks_msec()
	while t_reload >= 0 and Time.get_ticks_msec() - t0 < 6000: await get_tree().process_frame
	print("after reload ammo ", t_ammo)
	if "--img" in OS.get_cmdline_user_args():
		t_pitch = -0.03
		for i in 20: await get_tree().process_frame
		get_viewport().get_texture().get_image().save_png("/tmp/rt_hip.png")
		t_ads = true
		for i in 40: await get_tree().process_frame
		get_viewport().get_texture().get_image().save_png("/tmp/rt_ads.png")
	_exit_test()
	print("back in editor, chunks ", chunks.size(), " gun parent ", gun_root.get_parent().name)
	get_tree().quit()


func _perftest() -> void:
	_read_vxf("res://examples/m4.vxf")
	var t := Time.get_ticks_usec()
	for i in 100: _cast(Vector3(300, 10, -20), Vector3(-1, 0, 0.01).normalized())
	print("raycast hit x100: %.1f ms" % ((Time.get_ticks_usec() - t) / 1000.0))
	t = Time.get_ticks_usec()
	for i in 100: _cast(Vector3(300, 300, -20), Vector3(-1, 0.2, 0.01).normalized())
	print("raycast miss x100: %.1f ms" % ((Time.get_ticks_usec() - t) / 1000.0))
	mode = "add"; drag_axis = 0; drag_sign = 1; drag_surf = true; stick = true; tool = "rect"; mirror = true; depth = 1
	t = Time.get_ticks_usec(); _build_surface_map()
	print("surface map (once per drag): %.1f ms" % ((Time.get_ticks_usec() - t) / 1000.0))
	drag_start = Vector3i(8, -10, 0)
	t = Time.get_ticks_usec()
	for i in 10:
		drag_end = Vector3i(8, 10 + i, -60); _show_preview()
	print("rect 21x61 preview per mouse move: %.1f ms" % ((Time.get_ticks_usec() - t) / 10000.0))
	tool = "pencil"; act = {}
	t = Time.get_ticks_usec()
	for i in 30: _apply(_shape_cells(Vector3i(8, i - 10, -i), Vector3i(8, i - 9, -i - 1), 0, "line"))
	print("pencil drag step (apply + remesh): %.1f ms" % ((Time.get_ticks_usec() - t) / 30000.0))
	brush = 4; tool = "rect"; drag_start = Vector3i(2, -3, 0); _build_surface_map()
	t = Time.get_ticks_usec()
	for i in 10:
		drag_end = Vector3i(2, 3, -15 - i); _show_preview()
	print("pixel size 4 rect preview: %.1f ms" % ((Time.get_ticks_usec() - t) / 10000.0))
	t = Time.get_ticks_usec(); act = {}; _apply(_shape_cells(drag_start, drag_end, 0)); _commit()
	print("pixel size 4 rect apply: %.1f ms" % ((Time.get_ticks_usec() - t) / 1000.0))
	get_tree().quit()
