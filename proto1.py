import math
from os import path
from pathlib import Path
from xml.etree import ElementTree as ET
from decimal import getcontext
from functions import calc_feed_length, checkFileSize, extract_coords, get_bending_sequence, get_turn_direction, write_motor_command, write_motor_command
# import RPi.GPIO as GPIO

getcontext().prec = 6

MAX_FILE_SIZE_BYTES = 500 * 1024 * 1024  # 500 MiB
#xml_filepath = "2026geo/Rectangle5cm_XY-Plane_allplan_4Points.xml"
#xml_filepath = "2026geo/Rectangle5cm_XY-Plane_inverted_allplan_4Points.xml"
xml_filepath = "2026geo/XYZ_1_Quader5cm_Knick_5Points.xml"

try:
    filesize = checkFileSize(xml_filepath, MAX_FILE_SIZE_BYTES)
    print(f"Filesize: {filesize} bytes\nLimit: {MAX_FILE_SIZE_BYTES}")
except ValueError as e:
    print(f"Aborting: {e}")

with open(xml_filepath, 'rb') as f:
    raw_bytes = f.read()
    cleaned_bytes = raw_bytes.replace(b'noi:', b'')
root = ET.fromstring(cleaned_bytes)       


geo_coords = extract_coords(root)

for row in geo_coords:
    print(row)

#geo_distances: list[list[float]] = []
feed_length = calc_feed_length(geo_coords)
angles : list[list[float]] = []
orientations : list[list[str]] = []


for idx, row in enumerate(geo_coords):
    if idx + 2 < len(geo_coords):
        xy_turn_direction = get_turn_direction(row, geo_coords[idx + 1], geo_coords[idx + 2])
        yz_turn_direction = get_turn_direction([row[1], row[2]], geo_coords[idx + 1][1:], geo_coords[idx + 2][1:])
        orientations.append([xy_turn_direction, yz_turn_direction])


#calculate_lenght
for idx, row in enumerate(geo_coords):
    if idx + 2 < len(geo_coords):
        lengthxy_1 = math.sqrt(((geo_coords[idx + 1][0] - row[0]) ** 2 + (geo_coords[idx + 1][1] - row[1]) ** 2))
        lengthxy_2 = math.sqrt(((geo_coords[idx + 2][0] - geo_coords[idx + 1][0]) ** 2 + (geo_coords[idx + 2][1] - geo_coords[idx + 1][1]) ** 2))
        hypotxy_3  = math.sqrt(((geo_coords[idx + 2][0] - row[0])** 2 + (geo_coords[idx + 2][1] - row[1]) ** 2))
        lengthyz_1 = math.sqrt(((geo_coords[idx + 1][1] - row[1]) ** 2 + (geo_coords[idx + 1][2] - row[2]) ** 2))
        lengthyz_2 = math.sqrt(((geo_coords[idx + 2][1] - geo_coords[idx + 1][1]) ** 2 + (geo_coords[idx + 2][2] - geo_coords[idx + 1][2]) ** 2))
        hypotyz_3   = math.sqrt(((geo_coords[idx + 2][1] - row[1]) ** 2 + (geo_coords[idx + 2][2] - row[2]) ** 2))
        if lengthxy_1 == 0 or lengthxy_2 == 0:
            xy_angle = 0
        else: 
            xy_angle = math.degrees(math.acos((hypotxy_3 ** 2 - lengthxy_1 ** 2 - lengthxy_2 ** 2) / (-2 * lengthxy_1 * lengthxy_2)))
        if lengthyz_1 == 0 or lengthyz_2 == 0:
            xz_angle = 0
        else:
            xz_angle = math.degrees(math.acos((hypotyz_3 ** 2 - lengthyz_1 ** 2 - lengthyz_2 ** 2) / (-2 * lengthyz_1 * lengthyz_2)))
        angles.append([xy_angle, xz_angle])

result = get_bending_sequence(geo_coords)


print("Coordinates:", geo_coords)
print("Feed Length:", feed_length)
print("Orientations:", orientations)
print("Angles:", angles)
print("\n")
for i, bend in enumerate(result):
    print(f"Biegung {i + 1}: {bend}")


#Assure initial state of machine - open z axis (4mm), level bending, rotated cable backwards
z_axis_toggle = True

with open(Path(xml_filepath).stem + "_bending.gcode", "w") as f:
    f.write   ("MANUAL_STEPPER STEPPER=stepper_x ENABLE=1\n\
MANUAL_STEPPER STEPPER=stepper_y ENABLE=1\n\
MANUAL_STEPPER STEPPER=stepper_z ENABLE=1\n\
MANUAL_STEPPER STEPPER=wire_feed ENABLE=1\n\
MANUAL_STEPPER STEPPER=stepper_x SET_POSITION=0\n\
MANUAL_STEPPER STEPPER=stepper_y SET_POSITION=0\n\
MANUAL_STEPPER STEPPER=stepper_z SET_POSITION=0\n\
MANUAL_STEPPER STEPPER=wire_feed SET_POSITION=0\n")
    for i, bend in enumerate(feed_length):
        #feed
        write_motor_command("feed", bend, f)
        #close (z axis positive)
        if z_axis_toggle:
            write_motor_command("z", 4, f)
            z_axis_toggle = False
        if i >= len(result):
            break
        if i != 0:
            if abs(result[i]["rotation"]) > 180:
                f.write(f"ERROR ERROR Rotation angle of bend {i} is <-180/>180 degrees and would destroy the machine.")
                f.close()
                raise ValueError(f"Rotation angle of bend {i} is <-180/>180 degrees and would destroy the machine.")
            write_motor_command("y", result[i]["rotation"], f)
        write_motor_command("x", result[i]["bend_angle"], f)
        if result[i]["bend_angle"] > 5:
            #open (z axis negative)
            write_motor_command("z", 0, f)
            z_axis_toggle = True
            #unbend with open
            write_motor_command("x", 0, f)
        else: 
            write_motor_command("x", 0, f)
    write_motor_command("z", 0, f)
    write_motor_command("y", 0, f)
    write_motor_command("feed", 15, f)
        


#close
#rotate
#bend
#open
#unbend


#xy_phi = []
#orientation_xy = []
#xy_degree = []
#b = 0
#
#
#### XY Angle and orientation
#while b + 2 < len(x_val):
#    # feed length for cos check!
#    # spitze minus fuß!
#    x1_x = (x_val[b + 1]) - (x_val[b])
#    x1_y = (y_val[b + 1]) - (y_val[b])
#    x2_x = (x_val[b + 1]) - (x_val[b + 2])
#    x2_y = (y_val[b + 1]) - (y_val[b + 2])
#
#    dot = x1_x * x2_x + x1_y * x2_y
#    denom = math.sqrt(x1_x ** 2 + x1_y ** 2) * math.sqrt(x2_x ** 2 + x2_y ** 2)
#    #check for 0 which means the angle is 0/360 degrees and no bend is happening
#    if denom <= 1e-10:
#        phi_rad_xy = 0
#    else:
#        cos_phi = max (-1.0, min(1.0, dot / denom))
#        phi_rad_xy = math.acos(cos_phi)
#
#    phi_xy = phi_rad_xy * 180 / math.pi
#    bend_ang_xy = 180 - phi_xy
#    bend_ang_rad_xy = bend_ang_xy * math.pi / 180
#    if abs(bend_ang_xy - 180) < 1e-10:
#        xy_degree.append(0)
#        orientation_xy.append("NONE")    
#        
#    else:
#        xy_degree.append(bend_ang_xy)
#        orthv_x = x1_y * (-1) / 10000
#        orthv_y = x1_x / 10000
#        checkp_x = x_val[b] + orthv_x
#        checkp_y = y_val[b] + orthv_y
#        # Vektor Punkt von Gerade zu Punkt
#        c1_x = x_val[b + 2] - x_val[b]
#        c1_y = y_val[b + 2] - y_val[b]
#        normal_distxy_part = abs(c1_x * orthv_x + c1_y * orthv_y)
#        normal_distxy = (normal_distxy_part / math.sqrt((orthv_x ** 2 + orthv_y ** 2)))
#        c2_x = x_val[b + 2] - checkp_x
#        c2_y = y_val[b + 2] - checkp_y
#        normal_distxy2_part = abs(c2_x * orthv_x + c2_y * orthv_y)
#        normal_distxy2_checkp = (normal_distxy2_part / math.sqrt((orthv_x ** 2 + orthv_y ** 2)))
#        
#        if round(normal_distxy, 8) < round(normal_distxy2_checkp, 8):
#            orientation_xy.append("CCW")
#        else:
#            orientation_xy.append("CW")
#
#    
#    xy_phi.append(phi_xy)  #########CHANGE BETA TO BEND ANG ! ! ! ! !#####################################################
#
#
#
#    print("Bend ", b, ": Beta (XY Angle) is:", round(bend_ang_xy, 2), " // phi is", round(phi_xy, 5), " // Orientation is", orientation_xy[b], "Bending Angle is", xy_degree[b])
#    b += 1
#
#
#
#
#orientation_xz = []
#xz_phi = []
#xz_degree = []
#c = 0
#
##### XZ Angle and orientation #############
#while c + 2 < len(x_val):
#    # feed length for cos check!
#    # spitze minus fuß!
#    x1_x = (x_val[c + 1]) - (x_val[c])
#    x1_z = (z_val[c + 1]) - (z_val[c])
#    x2_x = (x_val[c + 1]) - (x_val[c + 2])
#    x2_z = (z_val[c + 1]) - (z_val[c + 2])
#    dot = x1_x * x2_x + x1_z * x2_z
#    denom = math.sqrt(x1_x ** 2 + x1_z ** 2) * math.sqrt(x2_x ** 2 + x2_z ** 2)
#    #check for 0 which means the angle is 0/360 degrees and no bend is happening
#    if denom <= 1e-10:
#        phi_rad_xz = 0
#    else:
#        cos_phi = max (-1.0, min(1.0, dot / denom))
#        phi_rad_xz = math.acos(cos_phi)
#
#    phi_xz = phi_rad_xz * 180 / math.pi
#    bend_ang_xz = 180 - phi_xz
#    bend_ang_rad_xz = bend_ang_xz * math.pi / 180
#    if abs(bend_ang_xz - 180) < 1e-9:
#        xz_degree.append(0)
#        orientation_xz.append("NONE")
#        
#    else:
#        xz_degree.append(bend_ang_xz)
#        ##Orientation Evluation
#        orthv2_x = x1_z * (-1) / 10000
#        orthv_z = x1_x / 10000
#        checkp_x = x_val[c] + orthv2_x
#        checkp_z = z_val[c] + orthv_z
#        # Vektor Punkt von Gerade zu Punkt
#        c1_x = x_val[c + 2] - x_val[c]
#        c1_z = z_val[c + 2] - z_val[c]
#        normal_distxz_part = abs(c1_x * orthv2_x + c1_z * orthv_z)
#        normal_distxz = (normal_distxz_part / math.sqrt((orthv2_x ** 2 + orthv_z ** 2)))
#        c2_x = x_val[c + 2] - checkp_x
#        c2_z = z_val[c + 2] - checkp_z
#        normal_distxz2_part = abs(c2_x * orthv2_x + c2_z * orthv_z)
#        normal_distxz2_checkp = (normal_distxz2_part / math.sqrt((orthv2_x ** 2 + orthv_z ** 2)))
#        if round(normal_distxz, 8) < round(normal_distxz2_checkp, 8):
#                orientation_xz.append("CCW")
#        else:
#                orientation_xz.append("CW")
#
#    xz_phi.append(
#        phi_xz)  #########CHANGE BETA TO BEND ANG ! ! ! ! !#####################################################
#
#    print("Bend ", c, "Gamma (XZ angle) is phi is", round(phi_xz, 5), "Orientation is", orientation_xz[c], "Bending Angle is", xz_degree[c])
#
#
#    c += 1
#
#
#