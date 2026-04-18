from pathlib import Path

import cadquery as cq

# Raspberry Pi 3 Model B enclosure with imported community 3D reference.
vendor_parts_dir = Path(__file__).resolve().parents[2] / "vendor" / "parts" / "raspberry-pi"
board_outline_dxf = vendor_parts_dir / "raspberry-pi-3-model-b-mechanical-drawing.dxf"
community_board_step = vendor_parts_dir / "rough-pi-model-bplus.step"
official_board_outline = cq.importers.importDXF(str(board_outline_dxf), include=["BOARD_OUTLINE"])
official_board_outline_bb = official_board_outline.val().BoundingBox()
community_board_reference_raw = cq.importers.importStep(str(community_board_step))

board_length = round(official_board_outline_bb.xlen, 3)
board_width = round(official_board_outline_bb.ylen, 3)
board_thickness = 1.5

if abs(board_length - 85.0) > 0.1 or abs(board_width - 56.0) > 0.1:
    raise ValueError(
        f"Expected Raspberry Pi 3 Model B outline near 85 x 56 mm, got {board_length} x {board_width} mm",
    )

mount_hole_diameter = 2.75
mount_hole_centers = (
    (3.5, 3.5),
    (3.5, 52.5),
    (61.5, 3.5),
    (61.5, 52.5),
)

clearance_x = 3.0
clearance_y = 3.0
wall_thickness = 3.0
floor_thickness = 3.0
internal_height = 24.0
outer_corner_radius = 5.0

standoff_diameter = 7.0
standoff_height = 5.0
standoff_pilot_diameter = 2.3
standoff_pilot_depth = 4.5

lid_thickness = 2.4
lid_lip_thickness = 2.0
lid_lip_depth = 6.0
lid_fit_gap = 0.35

vent_slot_length = 62.0
vent_slot_width = 3.0
vent_slot_pitch = 7.0
vent_slot_count = 4

io_fit_clearance = 0.8
gpio_fit_clearance = 0.7
sd_card_fit_clearance = 0.8
window_overlap_outside = 1.0

preview_lid_lift = 12.0

outer_min_x = -(clearance_x + wall_thickness)
outer_min_y = -(clearance_y + wall_thickness)
outer_length = board_length + 2 * (clearance_x + wall_thickness)
outer_width = board_width + 2 * (clearance_y + wall_thickness)
base_total_height = floor_thickness + internal_height

inner_min_x = -clearance_x
inner_min_y = -clearance_y
inner_length = board_length + 2 * clearance_x
inner_width = board_width + 2 * clearance_y
inner_corner_radius = outer_corner_radius - wall_thickness

board_bottom_z = floor_thickness + standoff_height


def orient_community_reference(reference: cq.Workplane) -> cq.Workplane:
    # The community STEP is modeled on the XZ plane and mirrored relative to the enclosure's datum.
    return (
        reference.rotate((0, 0, 0), (1, 0, 0), 90)
        .rotate((0, 0, 0), (0, 0, 1), 90)
        .rotate((board_length / 2, board_width / 2, 0), (board_length / 2, board_width / 2, 1), 180)
    )


community_board_reference = orient_community_reference(community_board_reference_raw)


def box_at(min_x: float, min_y: float, min_z: float, size_x: float, size_y: float, size_z: float) -> cq.Workplane:
    return (
        cq.Workplane("XY")
        .box(size_x, size_y, size_z, centered=(False, False, False))
        .translate((min_x, min_y, min_z))
    )


def extract_clipped_solids(
    reference: cq.Workplane,
    min_x: float,
    min_y: float,
    min_z: float,
    size_x: float,
    size_y: float,
    size_z: float,
) -> list[cq.Shape]:
    clipped = reference.val().intersect(box_at(min_x, min_y, min_z, size_x, size_y, size_z).val())
    return [solid for solid in clipped.Solids() if solid.Volume() > 1.0]


def extract_clipped_shape_solids(
    shape: cq.Shape,
    min_x: float,
    min_y: float,
    min_z: float,
    size_x: float,
    size_y: float,
    size_z: float,
) -> list[cq.Shape]:
    clipped = shape.intersect(box_at(min_x, min_y, min_z, size_x, size_y, size_z).val())
    return [solid for solid in clipped.Solids() if solid.Volume() > 1.0]


def shape_bb(shape: cq.Shape) -> cq.BoundBox:
    return shape.BoundingBox()


community_component_shape = community_board_reference.val().cut(
    box_at(0.0, 0.0, -0.05, board_length, board_width, board_thickness + 0.1).val(),
)


east_port_shapes = sorted(
    extract_clipped_solids(
        community_board_reference,
        board_length - 20.0,
        0.0,
        board_thickness + 0.05,
        25.0,
        board_width,
        24.0,
    ),
    key=lambda shape: shape_bb(shape).ymin,
)
south_port_shapes = sorted(
    extract_clipped_solids(
        community_board_reference,
        20.0,
        -3.5,
        board_thickness + 0.05,
        40.0,
        26.0,
        16.0,
    ),
    key=lambda shape: shape_bb(shape).xmin,
)
gpio_header_shape = max(
    extract_clipped_solids(
        community_board_reference,
        0.0,
        board_width - 10.0,
        board_thickness + 0.05,
        65.0,
        10.0,
        16.0,
    ),
    key=lambda shape: shape_bb(shape).xlen,
)
sd_card_slot_shape = extract_clipped_shape_solids(
    community_component_shape,
    -4.0,
    18.0,
    -2.0,
    20.0,
    20.0,
    2.1,
)

if len(east_port_shapes) != 3:
    raise ValueError(f"Expected 3 east-side port bodies from the community reference, got {len(east_port_shapes)}.")
if len(south_port_shapes) != 3:
    raise ValueError(f"Expected 3 south-side port bodies from the community reference, got {len(south_port_shapes)}.")
if len(sd_card_slot_shape) != 1:
    raise ValueError(f"Expected 1 west-side SD slot body from the community reference, got {len(sd_card_slot_shape)}.")

east_port_bbs = tuple(shape_bb(shape) for shape in east_port_shapes)
south_port_bbs = tuple(shape_bb(shape) for shape in south_port_shapes)
gpio_header_bb = shape_bb(gpio_header_shape)
sd_card_slot_bb = shape_bb(sd_card_slot_shape[0])

gpio_opening_min_x = gpio_header_bb.xmin - gpio_fit_clearance
gpio_opening_max_x = gpio_header_bb.xmax + gpio_fit_clearance
gpio_opening_min_y = gpio_header_bb.ymin - gpio_fit_clearance
gpio_opening_max_y = board_width + gpio_fit_clearance
gpio_opening_length = gpio_opening_max_x - gpio_opening_min_x
gpio_opening_width = gpio_opening_max_y - gpio_opening_min_y
gpio_opening_center_x = gpio_opening_min_x + gpio_opening_length / 2
gpio_opening_center_y = gpio_opening_min_y + gpio_opening_width / 2


def make_east_port_cutouts() -> cq.Workplane:
    cutouts = None
    for bbox in east_port_bbs:
        cutout = box_at(
            board_length + clearance_x - window_overlap_outside,
            bbox.ymin - io_fit_clearance,
            board_bottom_z + bbox.zmin - io_fit_clearance,
            wall_thickness + clearance_x + 2 * window_overlap_outside,
            bbox.ylen + 2 * io_fit_clearance,
            bbox.zlen + 2 * io_fit_clearance,
        )
        cutouts = cutout if cutouts is None else cutouts.union(cutout)
    return cutouts


def make_south_port_cutouts() -> cq.Workplane:
    cutouts = None
    for bbox in south_port_bbs:
        cutout = box_at(
            bbox.xmin - io_fit_clearance,
            outer_min_y - window_overlap_outside,
            board_bottom_z + bbox.zmin - io_fit_clearance,
            bbox.xlen + 2 * io_fit_clearance,
            wall_thickness + clearance_y + 2 * window_overlap_outside,
            bbox.zlen + 2 * io_fit_clearance,
        )
        cutouts = cutout if cutouts is None else cutouts.union(cutout)
    return cutouts


def make_west_sd_cutout() -> cq.Workplane:
    return box_at(
        outer_min_x - window_overlap_outside,
        sd_card_slot_bb.ymin - sd_card_fit_clearance,
        board_bottom_z + sd_card_slot_bb.zmin - sd_card_fit_clearance,
        wall_thickness + clearance_x + 2 * window_overlap_outside,
        sd_card_slot_bb.ylen + 2 * sd_card_fit_clearance,
        sd_card_slot_bb.zlen + 2 * sd_card_fit_clearance,
    )


def rounded_box(
    min_x: float,
    min_y: float,
    min_z: float,
    size_x: float,
    size_y: float,
    size_z: float,
    radius: float,
) -> cq.Workplane:
    solid = box_at(min_x, min_y, min_z, size_x, size_y, size_z)
    if radius > 0:
        solid = solid.edges("|Z").fillet(radius)
    return solid


def make_base() -> cq.Workplane:
    shell = rounded_box(
        outer_min_x,
        outer_min_y,
        0,
        outer_length,
        outer_width,
        base_total_height,
        outer_corner_radius,
    )
    cavity = rounded_box(
        inner_min_x,
        inner_min_y,
        floor_thickness,
        inner_length,
        inner_width,
        internal_height + 0.2,
        inner_corner_radius,
    )

    standoffs = (
        cq.Workplane("XY")
        .pushPoints(mount_hole_centers)
        .circle(standoff_diameter / 2)
        .extrude(board_bottom_z)
    )
    standoff_pilots = (
        cq.Workplane("XY")
        .workplane(offset=board_bottom_z - standoff_pilot_depth)
        .pushPoints(mount_hole_centers)
        .circle(standoff_pilot_diameter / 2)
        .extrude(standoff_pilot_depth + 0.2)
    )

    base = shell.cut(cavity).union(standoffs).cut(standoff_pilots)

    return base.cut(make_east_port_cutouts()).cut(make_south_port_cutouts()).cut(make_west_sd_cutout())


def make_lid() -> cq.Workplane:
    top = rounded_box(
        outer_min_x,
        outer_min_y,
        0,
        outer_length,
        outer_width,
        lid_thickness,
        outer_corner_radius,
    )

    lip_outer_min_x = inner_min_x + lid_fit_gap
    lip_outer_min_y = inner_min_y + lid_fit_gap
    lip_outer_length = inner_length - 2 * lid_fit_gap
    lip_outer_width = inner_width - 2 * lid_fit_gap
    lip_outer_radius = max(inner_corner_radius - lid_fit_gap, 0.6)

    lip_inner_min_x = lip_outer_min_x + lid_lip_thickness
    lip_inner_min_y = lip_outer_min_y + lid_lip_thickness
    lip_inner_length = lip_outer_length - 2 * lid_lip_thickness
    lip_inner_width = lip_outer_width - 2 * lid_lip_thickness
    lip_inner_radius = max(lip_outer_radius - lid_lip_thickness, 0.4)

    lip_outer = rounded_box(
        lip_outer_min_x,
        lip_outer_min_y,
        -lid_lip_depth,
        lip_outer_length,
        lip_outer_width,
        lid_lip_depth,
        lip_outer_radius,
    )
    lip_inner = rounded_box(
        lip_inner_min_x,
        lip_inner_min_y,
        -lid_lip_depth - 0.1,
        lip_inner_length,
        lip_inner_width,
        lid_lip_depth + 0.3,
        lip_inner_radius,
    )

    lid = top.union(lip_outer.cut(lip_inner))

    east_lip_reliefs = None
    east_lip_relief_min_x = lip_inner_min_x + lip_inner_length - io_fit_clearance
    east_lip_relief_max_x = lip_outer_min_x + lip_outer_length + io_fit_clearance
    for bbox in east_port_bbs:
        relief = box_at(
            east_lip_relief_min_x,
            bbox.ymin - io_fit_clearance,
            -lid_lip_depth - 0.1,
            east_lip_relief_max_x - east_lip_relief_min_x,
            bbox.ylen + 2 * io_fit_clearance,
            lid_lip_depth + 0.3,
        )
        east_lip_reliefs = relief if east_lip_reliefs is None else east_lip_reliefs.union(relief)

    lid = lid.cut(east_lip_reliefs)

    vent_start_y = 13.5
    vent_positions = [(board_length / 2, vent_start_y + index * vent_slot_pitch) for index in range(vent_slot_count)]
    vents = (
        cq.Workplane("XY")
        .workplane(offset=-0.1)
        .pushPoints(vent_positions)
        .slot2D(vent_slot_length, vent_slot_width, 0)
        .extrude(lid_thickness + 0.4)
    )

    gpio_opening = (
        cq.Workplane("XY")
        .workplane(offset=-0.1)
        .center(gpio_opening_center_x, gpio_opening_center_y)
        .rect(gpio_opening_length, gpio_opening_width)
        .extrude(lid_thickness + 0.4)
    )

    finger_notch = (
        cq.Workplane("XZ")
        .workplane(offset=outer_min_y - 1.0)
        .center(board_length / 2, -lid_lip_depth / 2)
        .slot2D(20.0, lid_lip_depth + lid_thickness + 2.0, 0)
        .extrude(wall_thickness + clearance_y + 2.0)
    )

    return lid.cut(vents).cut(gpio_opening).cut(finger_notch)


def make_board_reference() -> cq.Workplane:
    board = official_board_outline.extrude(board_thickness).translate((0, 0, board_bottom_z))
    holes = (
        cq.Workplane("XY")
        .workplane(offset=board_bottom_z - 0.1)
        .pushPoints(mount_hole_centers)
        .circle(mount_hole_diameter / 2)
        .extrude(board_thickness + 0.3)
    )
    return board.cut(holes)


def make_community_board_reference() -> cq.Workplane:
    return community_board_reference


def build() -> cq.Assembly:
    base = make_base()
    lid = make_lid()
    community_reference = make_community_board_reference()

    assembly = cq.Assembly(name="rpi_enclosure")
    assembly.add(base.val(), name="base", color=cq.Color(0.32, 0.35, 0.38))
    assembly.add(
        lid.val(),
        name="lid",
        color=cq.Color(0.79, 0.80, 0.82),
        loc=cq.Location(cq.Vector(0, 0, base_total_height + preview_lid_lift)),
    )
    assembly.add(
        community_reference.val(),
        name="community_rpi_reference",
        color=cq.Color(0.82, 0.33, 0.12),
        loc=cq.Location(cq.Vector(0, 0, board_bottom_z)),
    )
    return assembly


result = build()
