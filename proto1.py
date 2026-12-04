import math
from xml.etree import ElementTree as ET
from decimal import getcontext
from functions import checkFileSize, extract_coords
# import RPi.GPIO as GPIO

getcontext().prec = 6

MAX_FILE_SIZE_BYTES = 500 * 1024 * 1024  # 500 MiB
#xml_filepath = '2026geo/Rectangle5cm_XY-Plane_allplan_4Points.xml'
#xml_filepath = '2026geo/Rectangle5cm_XY-Plane_inverted_allplan_4Points.xml'
xml_filepath = '2026geo/XYZ_1_Quader5cm_Knick_5Points.xml'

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

geo_distances: list[list[float]] = []
feed_length = []

for idx_row, row in enumerate(geo_coords):
    if row == geo_coords[-1]:
        break
    geo_distances.append([])
    for idx_col, value in enumerate(row):
        geo_distances[idx_row].append(geo_coords[idx_row+1][idx_col] - geo_coords[idx_row][idx_col])

for idx_row, row in enumerate(geo_distances):
    feed_length.append(math.sqrt(sum(value ** 2 for value in row)))


print("this is bullshit and the x y and z values", geo_coords)
print("here come da feed length", feed_length)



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