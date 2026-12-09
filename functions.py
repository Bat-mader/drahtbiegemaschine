from dataclasses import dataclass
import math
import os
from pathlib import Path
from typing import TextIO
from xml.etree import ElementTree as ET
from decimal import getcontext

def dot(a, b):
    return sum(a[i] * b[i] for i in range(3))


def cross(a, b):
    return [
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0]
    ]


def length(v):
    return math.sqrt(dot(v, v))


def normalize(v):
    l = length(v)

    if l < 1e-9:
        raise ValueError("Zero-length vector")

    return [x / l for x in v]


def rotate_vector(v, axis, angle):
    """Rodrigues rotation formula. Angle in radians."""

    c = math.cos(angle)
    s = math.sin(angle)

    axv = cross(axis, v)
    d = dot(axis, v)

    return [
        v[i] * c + axv[i] * s + axis[i] * d * (1 - c)
        for i in range(3)
    ]


def write_motor_command(axis: str, value: float, file: TextIO ):
    """
    Write motor commands to a file.

    """
    motor_name : str = ""
    speed : int = 0
    acceleration : int = 0

    match axis:    
        case "x":
            # Bending
            motor_name = "stepper_x"
            acceleration = 75       # 75: pretty good
            speed = 50              # 50: pretty good
            
        case "y":
            # Rotation
            motor_name = "stepper_y"
            acceleration = 50
            speed = 150
        case "z":
            # Open/Close
            motor_name = "stepper_z"
            acceleration = 50   # 75: pretty quick
            speed = 4           # 5: pretty quick
        case "feed":
            # Feed
            motor_name = "wire_feed"    
            acceleration = 50
            speed = 100

    file.write(f"MANUAL_STEPPER STEPPER={motor_name} MOVE={value} SPEED={speed} ACCEL={acceleration}\n")


def get_bending_sequence(geo_coords):

    if len(geo_coords) < 3:
        return []

    # Initial wire orientation:
    # Feed direction +X, bending direction +Y
    bend_direction = [0.0, 1.0, 0.0]

    # The first wire segment must point along +X
    initial_direction = normalize([
        geo_coords[1][i] - geo_coords[0][i]
        for i in range(3)
    ])

    if length(cross(initial_direction, [1, 0, 0])) > 1e-6:
        raise ValueError(
            "First wire segment must follow the +X feed direction"
        )

    bending_sequence = []

    for idx in range(len(geo_coords) - 2):

        p1 = geo_coords[idx]
        p2 = geo_coords[idx + 1]
        p3 = geo_coords[idx + 2]

        # Incoming and outgoing directions
        a = normalize([
            p2[i] - p1[i] for i in range(3)
        ])

        b = normalize([
            p3[i] - p2[i] for i in range(3)
        ])

        # Calculate actual spatial bend angle
        axb = cross(a, b)
        cross_length = length(axb)
        d = dot(a, b)

        bend_angle = math.atan2(cross_length, d)

        # Straight continuation: no bending necessary
        if cross_length < 1e-9 and d > 0:
            bending_sequence.append({
                "rotation": 0.0,
                "bend_angle": 0.0
            })
            continue

        # A 180-degree reversal has no uniquely defined bend plane
        if cross_length < 1e-9 and d < 0:
            raise ValueError(
                f"180-degree reversal at point {idx + 1}: "
                "bend plane is ambiguous"
            )

        # Desired bending direction perpendicular to incoming wire
        desired_direction = [
            b[i] - d * a[i]
            for i in range(3)
        ]

        desired_direction = normalize(desired_direction)

        # Remove numerical drift from current bending direction
        current_direction = [
            bend_direction[i] - dot(bend_direction, a) * a[i]
            for i in range(3)
        ]

        current_direction = normalize(current_direction)

        # Calculate signed wire rotation
        rotation_cross = dot(
            a,
            cross(current_direction, desired_direction)
        )

        rotation_dot = dot(
            current_direction,
            desired_direction
        )

        rotation_angle = math.atan2(
            rotation_cross,
            rotation_dot
        )

        # Align bending direction with desired direction
        aligned_direction = rotate_vector(
            current_direction,
            a,
            rotation_angle
        )

        # Actual spatial bending axis
        bending_axis = normalize(cross(a, b))

        # Transport local bending direction through the bend
        bend_direction = rotate_vector(
            aligned_direction,
            bending_axis,
            bend_angle
        )

        bending_sequence.append({
            "rotation": math.degrees(rotation_angle),
            "bend_angle": math.degrees(bend_angle)
        })

    return bending_sequence

def extract_coords(root: ET.Element) -> list[list[float]]:
    x_val: list[int] = []
    y_val: list[int] = []
    z_val: list[int] = []
    min_values: list[int] = [0, 0, 0]

    for geo_point in root.iter("GEO_POINT"):
        x = int(geo_point.attrib["x"])
        y = int(geo_point.attrib["y"])
        z = int(geo_point.attrib["z"])

        x_val.append(x)
        y_val.append(y)
        z_val.append(z)

        if x < min_values[0]:
            min_values[0] = x
        if y < min_values[1]:
            min_values[1] = y
        if z < min_values[2]:
            min_values[2] = z

    offset_x = min(0, min_values[0])
    offset_y = min(0, min_values[1])
    offset_z = min(0, min_values[2])

    return_values: list[list[float]] = []
    for x, y, z in zip(x_val, y_val, z_val):
        return_values.append([
            float(x - offset_x),
            float(y - offset_y),
            float(z - offset_z),
        ])

    return return_values

def calc_feed_length(geo_coords: list[list[float]]) -> list[float]:
    geo_distances: list[list[float]] = []
    feed_length: list[float] = []

    for idx_row, row in enumerate(geo_coords):
        if row == geo_coords[-1]:
            break
        geo_distances.append([])
        for idx_col, value in enumerate(row):
            geo_distances[idx_row].append(geo_coords[idx_row+1][idx_col] - geo_coords[idx_row][idx_col])

    for idx_row, row in enumerate(geo_distances):
        feed_length.append(math.sqrt(sum(value ** 2 for value in row)))
    return feed_length

def get_turn_direction(p1, p2, p3):
    ax = p2[0] - p1[0]
    ay = p2[1] - p1[1]

    bx = p3[0] - p2[0]
    by = p3[1] - p2[1]

    determinant = ax * by - ay * bx

    if determinant > 0:
        return "counterclockwise"
    elif determinant < 0:
        return "clockwise"
    else:
        return "straight"


def checkFileSize(filepath: os.PathLike[str] | str, MAX_FILE_SIZE_BYTES: int) ->int:
    path = Path(filepath)
    file_size = path.stat().st_size
    if file_size > MAX_FILE_SIZE_BYTES:
        size_mb = file_size / (1024 * 1024)
        raise ValueError(
            f"File '{filepath}' is too large: {size_mb:.1f} MB "
            f"(Limit: {MAX_FILE_SIZE_BYTES / (1024 * 1024):.0f} MB)."
        )
    return file_size

####TODO: create returned list [feedlength, angleXY, OrientationXY, angleXZ, OrientationXZ] test it against inverted and different orientation -> is this even the newest version or old abandonded?
def processFile(root: ET.Element): 
    print("this is bullshit and the x y and z values")

    # for child in root[1][0][2][0][0]:
    #  print(child.attrib, child.tag)
    x_val = []
    y_val = []
    z_val = []
    getcontext().prec = 6
    for GEO_POINT in root.iter("GEO_POINT"):
        x_val.append(GEO_POINT.attrib["x"])
        y_val.append(GEO_POINT.attrib["z"])
        z_val.append(GEO_POINT.attrib["y"])
        # elif GEO_POINT.attrib == "y":
        # y_values.append(hasattr(y))
    # elif GEO_POINT.attrib == "z":
    # z_value.append(hasattr(z))

    # convert to float:
    for index, item in enumerate(x_val):
        x_val[index] = float(item)

    for index, item in enumerate(y_val):
        y_val[index] = float(item)

    for index, item in enumerate(z_val):
        z_val[index] = float(item)

    print(x_val)
    print(y_val)
    print(z_val)

    xn = 0
    yn = 0
    zn = 0

    x_distance = []
    y_distance = []
    z_distance = []

    size_of_x_values = len(x_val)
    while xn < size_of_x_values - 1:
        x_1 = x_val[xn]
        x_2 = x_val[xn + 1]
        dist_x = (x_2) - (x_1)
        #  print("Distance between", dist_x)
        x_distance.append(dist_x)
        xn += 1
    print("X Distances", x_distance)

    size_of_y_values = len(y_val)
    while yn < size_of_y_values - 1:
        y_1 = y_val[yn]
        y_2 = y_val[yn + 1]
        dist_y = float(y_2) - float(y_1)
        #  print("Distance between", dist_y)
        y_distance.append(dist_y)
        yn += 1
    print("Y Distances", y_distance)

    size_of_z_values = len(z_val)
    while zn < size_of_z_values - 1:
        z_1 = z_val[zn]
        z_2 = z_val[zn + 1]
        dist_z = float(z_2) - float(z_1)
        # print("Distance between", dist_z)
        z_distance.append(dist_z)
        zn += 1
    print("Z Distances", z_distance)
    # print("here come da feed length")
    # Distances saved in x_distance, y and z_distance

    feed_length = []
    xy_length = []

    ### Feed Length ###
    a = 0
    while a < len(x_distance):
        x_dist = x_distance[a]
        y_dist = y_distance[a]
        z_dist = z_distance[a]
        length = math.sqrt((x_dist ** 2 + z_dist ** 2 + y_dist ** 2))
        feed_length.append(length)
        xy = math.sqrt(x_dist ** 2 + y_dist ** 2)
        xy_length.append(xy)
        a += 1
    print("here come da feed length", feed_length)

    xy_phi = []
    orientation_xy = []
    xy_degree = []
    b = 0


    ### XY Angle and orientation
    while b + 2 < len(x_val):
        # feed length for cos check!
        # spitze minus fuß!
        x1_x = (x_val[b + 1]) - (x_val[b])
        x1_y = (y_val[b + 1]) - (y_val[b])
        x2_x = (x_val[b + 1]) - (x_val[b + 2])
        x2_y = (y_val[b + 1]) - (y_val[b + 2])

        dot = x1_x * x2_x + x1_y * x2_y
        denom = math.sqrt(x1_x ** 2 + x1_y ** 2) * math.sqrt(x2_x ** 2 + x2_y ** 2)
        #check for 0 which means the angle is 0/360 degrees and no bend is happening
        if denom <= 1e-10:
            phi_rad_xy = 0
        else:
            cos_phi = max (-1.0, min(1.0, dot / denom))
            phi_rad_xy = math.acos(cos_phi)

        phi_xy = phi_rad_xy * 180 / math.pi
        bend_ang_xy = 180 - phi_xy
        bend_ang_rad_xy = bend_ang_xy * math.pi / 180
        if abs(bend_ang_xy - 180) < 1e-10:
            xy_degree.append(0)
            orientation_xy.append("NONE")    

        else:
            xy_degree.append(bend_ang_xy)
            orthv_x = x1_y * (-1) / 10000
            orthv_y = x1_x / 10000
            checkp_x = x_val[b] + orthv_x
            checkp_y = y_val[b] + orthv_y
            # Vektor Punkt von Gerade zu Punkt
            c1_x = x_val[b + 2] - x_val[b]
            c1_y = y_val[b + 2] - y_val[b]
            normal_distxy_part = abs(c1_x * orthv_x + c1_y * orthv_y)
            normal_distxy = (normal_distxy_part / math.sqrt((orthv_x ** 2 + orthv_y ** 2)))
            c2_x = x_val[b + 2] - checkp_x
            c2_y = y_val[b + 2] - checkp_y
            normal_distxy2_part = abs(c2_x * orthv_x + c2_y * orthv_y)
            normal_distxy2_checkp = (normal_distxy2_part / math.sqrt((orthv_x ** 2 + orthv_y ** 2)))

            if round(normal_distxy, 8) < round(normal_distxy2_checkp, 8):
                orientation_xy.append("CCW")
            else:
                orientation_xy.append("CW")


        xy_phi.append(phi_xy)  #########CHANGE BETA TO BEND ANG ! ! ! ! !#####################################################



        print("Bend ", b, ": Beta (XY Angle) is:", round(bend_ang_xy, 2), " // phi is", round(phi_xy, 5), " // Orientation is", orientation_xy[b], "Bending Angle is", xy_degree[b])
        b += 1




    orientation_xz = []
    xz_phi = []
    xz_degree = []
    c = 0

    #### XZ Angle and orientation #############
    while c + 2 < len(x_val):
        # feed length for cos check!
        # spitze minus fuß!
        x1_x = (x_val[c + 1]) - (x_val[c])
        x1_z = (z_val[c + 1]) - (z_val[c])
        x2_x = (x_val[c + 1]) - (x_val[c + 2])
        x2_z = (z_val[c + 1]) - (z_val[c + 2])
        dot = x1_x * x2_x + x1_z * x2_z
        denom = math.sqrt(x1_x ** 2 + x1_z ** 2) * math.sqrt(x2_x ** 2 + x2_z ** 2)
        #check for 0 which means the angle is 0/360 degrees and no bend is happening
        if denom <= 1e-10:
            phi_rad_xz = 0
        else:
            cos_phi = max (-1.0, min(1.0, dot / denom))
            phi_rad_xz = math.acos(cos_phi)

        phi_xz = phi_rad_xz * 180 / math.pi
        bend_ang_xz = 180 - phi_xz
        bend_ang_rad_xz = bend_ang_xz * math.pi / 180
        if abs(bend_ang_xz - 180) < 1e-9:
            xz_degree.append(0)
            orientation_xz.append("NONE")

        else:
            xz_degree.append(bend_ang_xz)
            ##Orientation Evluation
            orthv2_x = x1_z * (-1) / 10000
            orthv_z = x1_x / 10000
            checkp_x = x_val[c] + orthv2_x
            checkp_z = z_val[c] + orthv_z
            # Vektor Punkt von Gerade zu Punkt
            c1_x = x_val[c + 2] - x_val[c]
            c1_z = z_val[c + 2] - z_val[c]
            normal_distxz_part = abs(c1_x * orthv2_x + c1_z * orthv_z)
            normal_distxz = (normal_distxz_part / math.sqrt((orthv2_x ** 2 + orthv_z ** 2)))
            c2_x = x_val[c + 2] - checkp_x
            c2_z = z_val[c + 2] - checkp_z
            normal_distxz2_part = abs(c2_x * orthv2_x + c2_z * orthv_z)
            normal_distxz2_checkp = (normal_distxz2_part / math.sqrt((orthv2_x ** 2 + orthv_z ** 2)))
            if round(normal_distxz, 8) < round(normal_distxz2_checkp, 8):
                    orientation_xz.append("CCW")
            else:
                    orientation_xz.append("CW")

        xz_phi.append(
            phi_xz)  #########CHANGE BETA TO BEND ANG ! ! ! ! !#####################################################

        print("Bend ", c, "Gamma (XZ angle) is phi is", round(phi_xz, 5), "Orientation is", orientation_xz[c], "Bending Angle is", xz_degree[c])


        c += 1