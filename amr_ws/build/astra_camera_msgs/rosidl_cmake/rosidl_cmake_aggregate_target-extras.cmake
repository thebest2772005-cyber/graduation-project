# generated from rosidl_cmake/cmake/rosidl_cmake_aggregate_target-extras.cmake.in

# Create a convenience aggregate target astra_camera_msgs::astra_camera_msgs
# that links all generated interface targets, so downstream packages can use
# a single modern CMake target name instead of ${astra_camera_msgs_TARGETS}.
if(astra_camera_msgs_TARGETS AND NOT TARGET astra_camera_msgs::astra_camera_msgs)
  add_library(astra_camera_msgs::astra_camera_msgs INTERFACE IMPORTED)
  set_target_properties(astra_camera_msgs::astra_camera_msgs PROPERTIES
    INTERFACE_LINK_LIBRARIES "${astra_camera_msgs_TARGETS}")
endif()
