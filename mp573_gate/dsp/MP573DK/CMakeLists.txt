cmake_minimum_required(VERSION 3.22)
project(MP573DK VERSION 0.1.0)
set(CMAKE_CXX_STANDARD 17)
set(JUCE_DIR "" CACHE PATH "Path to the JUCE source tree (git clone --branch 9.0.6 https://github.com/juce-framework/JUCE)")
if(NOT JUCE_DIR AND EXISTS "C:/JUCE/CMakeLists.txt")
  set(JUCE_DIR "C:/JUCE")
endif()
if(NOT JUCE_DIR)
  message(FATAL_ERROR "Set -DJUCE_DIR=<path to JUCE>")
endif()
add_subdirectory(${JUCE_DIR} JUCE)

juce_add_plugin(MP573DK
  COMPANY_NAME "V Doan Audio"
  PLUGIN_MANUFACTURER_CODE VDoa
  PLUGIN_CODE M573
  FORMATS VST3
  PRODUCT_NAME "MP573 DK"
  IS_SYNTH FALSE
  NEEDS_MIDI_INPUT FALSE
  NEEDS_MIDI_OUTPUT FALSE
  COPY_PLUGIN_AFTER_BUILD FALSE)
target_sources(MP573DK PRIVATE Source/PluginProcessor.cpp)
target_compile_definitions(MP573DK PUBLIC JUCE_WEB_BROWSER=0 JUCE_USE_CURL=0 JUCE_VST3_CAN_REPLACE_VST2=0)
target_link_libraries(MP573DK PRIVATE juce::juce_audio_utils juce::juce_dsp
  PUBLIC juce::juce_recommended_config_flags juce::juce_recommended_lto_flags juce::juce_recommended_warning_flags)

# offline render of the same engine, for the gates (FR / THD / CPU against the DK oracle)
juce_add_console_app(mp573_render PRODUCT_NAME "mp573_render")
target_sources(mp573_render PRIVATE Tools/render.cpp)
target_compile_definitions(mp573_render PRIVATE JUCE_WEB_BROWSER=0 JUCE_USE_CURL=0)
target_link_libraries(mp573_render PRIVATE juce::juce_dsp PUBLIC juce::juce_recommended_config_flags)
