# Add a simulator-only UI test target after the production IPA has been built.
require 'xcodeproj'

path, source = ARGV
abort 'expected generated xcodeproj and Swift source' unless path && source
project = Xcodeproj::Project.open(path)
app = project.targets.find { |target| target.product_type == 'com.apple.product-type.application' }
abort 'generated project has no application target' unless app
name = 'GarageFilesUITests'
abort 'UI test target already exists' if project.targets.any? { |target| target.name == name }
target = project.new_target(:ui_test_bundle, name, :ios, '15.0')
target.add_dependency(app)
test_file = project.main_group.new_file(File.expand_path(source))
target.source_build_phase.add_file_reference(test_file)
target.build_configurations.each do |config|
  config.build_settings.merge!(
    'GENERATE_INFOPLIST_FILE' => 'YES',
    # Do not inherit an empty product name from the generated project;
    # Xcode otherwise links directly to -Runner.app/PlugIns/.xctest.
    'PRODUCT_NAME' => name,
    'EXECUTABLE_NAME' => name,
    'PRODUCT_BUNDLE_IDENTIFIER' => 'io.github.kqi5q.garagemobile.filesuitests',
    'SWIFT_VERSION' => '5.0',
    'TEST_TARGET_NAME' => app.name,
    'TARGETED_DEVICE_FAMILY' => '1'
  )
end
attributes = project.root_object.attributes['TargetAttributes'] ||= {}
attributes[target.uuid] = { 'TestTargetID' => app.uuid }
project.save

scheme = Xcodeproj::XCScheme.new
scheme.add_build_target(app)
scheme.add_test_target(target)
scheme.save_as(path, name, true)
