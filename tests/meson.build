python_module = import('python')
python = python_module.find_installation('python3', required: false, modules: ['pytest', 'pytest_mock'])

if not python.found()
  subdir_done()
endif

test_env = environment()
test_env.prepend('PYTHONPATH', meson.project_source_root() / 'src')
test_env.prepend('PYTHONPATH', meson.project_source_root())
test_env.set('GSETTINGS_BACKEND', 'memory')

unit_tests = [
  'unit_tests/test_ax_action.py',
  'unit_tests/test_ax_cache_manager.py',
  'unit_tests/test_ax_collection.py',
  'unit_tests/test_ax_component.py',
  'unit_tests/test_ax_document.py',
  'unit_tests/test_ax_device_manager.py',
  'unit_tests/test_ax_event_synthesizer.py',
  'unit_tests/test_ax_hypertext.py',
  'unit_tests/test_ax_utilities_hypertext.py',
  'unit_tests/test_ax_object.py',
  'unit_tests/test_ax_selection.py',
  'unit_tests/test_ax_table.py',
  'unit_tests/test_ax_text.py',
  'unit_tests/test_ax_utilities.py',
  'unit_tests/test_ax_utilities_action.py',
  'unit_tests/test_ax_utilities_component.py',
  'unit_tests/test_ax_utilities_application.py',
  'unit_tests/test_ax_utilities_document.py',
  'unit_tests/test_ax_utilities_object.py',
  'unit_tests/test_ax_utilities_relation.py',
  'unit_tests/test_ax_utilities_role.py',
  'unit_tests/test_ax_utilities_selection.py',
  'unit_tests/test_ax_utilities_state.py',
  'unit_tests/test_ax_utilities_text.py',
  'unit_tests/test_ax_value.py',
  'unit_tests/test_braille.py',
  'unit_tests/test_braille_presenter.py',
  'unit_tests/test_bypass_mode_manager.py',
  'unit_tests/test_caret_navigator.py',
  'unit_tests/test_chat_presenter.py',
  'unit_tests/test_command_manager.py',
  'unit_tests/test_command_registry.py',
  'unit_tests/test_dbus_service.py',
  'unit_tests/test_debugging_tools_manager.py',
  'unit_tests/test_document_presenter.py',
  'unit_tests/test_dummy_speech_server.py',
  'unit_tests/test_event_manager.py',
  'unit_tests/test_event_utilities.py',
  'unit_tests/test_extension.py',
  'unit_tests/test_extension_loader.py',
  'unit_tests/test_flat_review_presenter.py',
  'unit_tests/test_focus_manager.py',
  'unit_tests/test_gsettings_registry.py',
  'unit_tests/test_gsettings_schema_generator.py',
  'unit_tests/test_help_documentation_generator.py',
  'unit_tests/test_input_event.py',
  'unit_tests/test_input_event_manager.py',
  'unit_tests/test_integration_retry.py',
  'unit_tests/test_keybindings.py',
  'unit_tests/test_label_inference.py',
  'unit_tests/test_language_utilities.py',
  'unit_tests/test_learn_mode_presenter.py',
  'unit_tests/test_live_region_presenter.py',
  'unit_tests/test_localized_strings.py',
  'unit_tests/test_notification_presenter.py',
  'unit_tests/test_object_navigator.py',
  'unit_tests/test_orca_modifier_manager.py',
  'unit_tests/test_output_reader.py',
  'unit_tests/test_output_recorder.py',
  'unit_tests/test_preferences_grid_base.py',
  'unit_tests/test_presentables_catalog.py',
  'unit_tests/test_presentation_manager.py',
  'unit_tests/test_pronunciation_dictionary_manager.py',
  'unit_tests/test_profile_manager.py',
  'unit_tests/test_say_all_presenter.py',
  'unit_tests/test_script_manager.py',
  'unit_tests/test_sleep_mode_manager.py',
  'unit_tests/test_sound.py',
  'unit_tests/test_speech_generator.py',
  'unit_tests/test_speech_manager.py',
  'unit_tests/test_speech_presenter.py',
  'unit_tests/test_speechdispatcherfactory.py',
  'unit_tests/test_speechserver.py',
  'unit_tests/test_structural_navigator.py',
  'unit_tests/test_system_information_presenter.py',
  'unit_tests/test_typing_echo_presenter.py',
  'unit_tests/test_table_navigator.py',
  'unit_tests/test_text_selection_manager.py',
  'unit_tests/test_text_selection_presenter.py',
  'unit_tests/test_web_script_utilities.py',
  'unit_tests/test_where_am_i_presenter.py',
]

foreach test_file : unit_tests
  test_name = test_file.split('/')[-1].split('.')[0]
  test(
    test_name,
    python,
    args: ['-m', 'pytest', files(test_file), '-v'],
    env: test_env,
    suite: 'unit',
    timeout: test_name == 'test_help_documentation_generator' ? 300 : 120,
  )
endforeach

generated_documentation = {
  'generated-dbus-documentation-current': '../tools/generate_dbus_documentation.py',
  'generated-gsettings-documentation-current': '../tools/generate_gsettings_documentation.py',
  'generated-help-preview-current': '../tools/generate_help_documentation.py',
}

foreach test_name, generator : generated_documentation
  test(
    test_name,
    python,
    args: [files(generator), '--check'],
    env: test_env,
    suite: 'unit',
    timeout: 120,
  )
endforeach

orca_integration_tests = {
  'core': [
    'integration_tests/core/test_brlapi_routing.py',
    'integration_tests/core/test_browser_accessibility.py',
    'integration_tests/core/test_dbus_with_orca.py',
    'integration_tests/core/test_extension_controller.py',
    'integration_tests/core/test_gsettings.py',
    'integration_tests/core/test_inaccessible_app.py',
    'integration_tests/core/test_keyboard_layouts.py',
    'integration_tests/core/test_learn_mode.py',
  ],
  'preferences': [
    'integration_tests/preferences/test_keybinding_capture.py',
    'integration_tests/preferences/test_keybinding_layouts.py',
    'integration_tests/preferences/test_preferences.py',
    'integration_tests/preferences/test_preferences_extensions.py',
    'integration_tests/preferences/test_preferences_keybindings.py',
    'integration_tests/preferences/test_preferences_navigation.py',
    'integration_tests/preferences/test_preferences_profiles.py',
    'integration_tests/preferences/test_preferences_pronunciation.py',
    'integration_tests/preferences/test_preferences_subpages.py',
    'integration_tests/preferences/test_preferences_text_attributes.py',
  ],
  'caja': ['integration_tests/file_manager/test_caja.py'],
  'dolphin': ['integration_tests/file_manager/test_dolphin.py'],
  'nautilus': ['integration_tests/file_manager/test_nautilus.py'],
  'calc': [
    'integration_tests/calc/test_calc_long_text.py',
    'integration_tests/calc/test_calc_merged_cells.py',
    'integration_tests/calc/test_calc_navigation.py',
    'integration_tests/calc/test_calc_pivot_table.py',
  ],
  'writer': [
    'integration_tests/writer/test_writer_braille.py',
    'integration_tests/writer/test_writer_caret_navigation.py',
    'integration_tests/writer/test_writer_clipboard.py',
    'integration_tests/writer/test_writer_inline_objects.py',
    'integration_tests/writer/test_writer_language_switching.py',
    'integration_tests/writer/test_writer_merged_cells.py',
    'integration_tests/writer/test_writer_page_reading.py',
    'integration_tests/writer/test_writer_spellcheck.py',
    'integration_tests/writer/test_writer_structural_navigation.py',
    'integration_tests/writer/test_writer_text_attributes.py',
    'integration_tests/writer/test_writer_voices.py',
    'integration_tests/writer/test_writer_typing_echo.py',
  ],
  'pdf': [
    'integration_tests/pdf/test_caret_native_caret_disabled.py',
    'integration_tests/pdf/test_caret_navigation.py',
    'integration_tests/pdf/test_caret_selection.py',
    'integration_tests/pdf/test_caret_selection_unvisited_page.py',
    'integration_tests/pdf/test_native_navigation.py',
    'integration_tests/pdf/test_native_selection.py',
    'integration_tests/pdf/test_pdf_document_objects.py',
    'integration_tests/pdf/test_pdf_wrapped_paragraph.py',
    'integration_tests/pdf/test_say_all.py',
    'integration_tests/pdf/test_selection_page_boundaries.py',
  ],
  'gtk': [
    'integration_tests/gtk/test_gtk_announcement.py',
    'integration_tests/gtk/test_gtk_braille.py',
    'integration_tests/gtk/test_gtk_braille_panning.py',
    'integration_tests/gtk/test_gtk_braille_presenter_commands.py',
    'integration_tests/gtk/test_gtk_button_name_change.py',
    'integration_tests/gtk/test_gtk_buttons.py',
    'integration_tests/gtk/test_gtk_caret_navigation.py',
    'integration_tests/gtk/test_gtk_caret_navigation_document_windows.py',
    'integration_tests/gtk/test_gtk_caret_navigation_orca_controlled.py',
    'integration_tests/gtk/test_gtk_caret_navigation_orca_controlled_blank_line.py',
    'integration_tests/gtk/test_gtk_caret_navigation_word_boundaries.py',
    'integration_tests/gtk/test_gtk_caret_selection_text_view.py',
    'integration_tests/gtk/test_gtk_clipboard.py',
    'integration_tests/gtk/test_gtk_combo_box.py',
    'integration_tests/gtk/test_gtk_drop_down.py',
    'integration_tests/gtk/test_gtk_entry_caret_navigation.py',
    'integration_tests/gtk/test_gtk_entry_completion.py',
    'integration_tests/gtk/test_gtk_expander.py',
    'integration_tests/gtk/test_gtk_flat_review_commands.py',
    'integration_tests/gtk/test_gtk_flat_review_find.py',
    'integration_tests/gtk/test_gtk_flat_review_focus_tracking.py',
    'integration_tests/gtk/test_gtk_flat_review_move_commands.py',
    'integration_tests/gtk/test_gtk_flat_review_text_view.py',
    'integration_tests/gtk/test_gtk_flat_review_tree_view.py',
    'integration_tests/gtk/test_gtk_flat_review_window_change.py',
    'integration_tests/gtk/test_gtk_hidden_widgets.py',
    'integration_tests/gtk/test_gtk_mouse_presenter_commands.py',
    'integration_tests/gtk/test_gtk_multi_select_list.py',
    'integration_tests/gtk/test_gtk_notifications.py',
    'integration_tests/gtk/test_gtk_presentables.py',
    'integration_tests/gtk/test_gtk_presentables_expander.py',
    'integration_tests/gtk/test_gtk_presentables_text_view.py',
    'integration_tests/gtk/test_gtk_redundant_names.py',
    'integration_tests/gtk/test_gtk_repeated_symbols_text_view.py',
    'integration_tests/gtk/test_gtk_say_all_navigation.py',
    'integration_tests/gtk/test_gtk_say_all_styles.py',
    'integration_tests/gtk/test_gtk_say_all_text_view.py',
    'integration_tests/gtk/test_gtk_sleep_and_bypass_modes.py',
    'integration_tests/gtk/test_gtk_speech_presenter_commands.py',
    'integration_tests/gtk/test_gtk_speech_voice_parameters.py',
    'integration_tests/gtk/test_gtk_spinbutton.py',
    'integration_tests/gtk/test_gtk_text_view_clipboard.py',
    'integration_tests/gtk/test_gtk_text_view_emoji.py',
    'integration_tests/gtk/test_gtk_toolbar.py',
    'integration_tests/gtk/test_gtk_tree_view.py',
    'integration_tests/gtk/test_gtk_tri_state_checkbox.py',
    'integration_tests/gtk/test_gtk_typing_echo.py',
    'integration_tests/gtk/test_gtk_uppercase.py',
    'integration_tests/gtk/test_gtk_voice_sets.py',
    'integration_tests/gtk/test_gtk_widget_notebook.py',
    'integration_tests/gtk/test_gtk_window_title.py',
    'integration_tests/gtk/test_gtk_word_counts.py',
  ],
  'qt': [
    'integration_tests/qt/test_qt_braille.py',
    'integration_tests/qt/test_qt_braille_panning.py',
    'integration_tests/qt/test_qt_clipboard.py',
    'integration_tests/qt/test_qt_combo_box.py',
    'integration_tests/qt/test_qt_disclosure.py',
    'integration_tests/qt/test_qt_entry_caret_navigation.py',
    'integration_tests/qt/test_qt_entry_completion.py',
    'integration_tests/qt/test_qt_flat_review_focus_tracking.py',
    'integration_tests/qt/test_qt_flat_review_text_view.py',
    'integration_tests/qt/test_qt_flat_review_window_change.py',
    'integration_tests/qt/test_qt_item_views.py',
    'integration_tests/qt/test_qt_plain_text_view.py',
    'integration_tests/qt/test_qt_progress.py',
    'integration_tests/qt/test_qt_say_all_navigation.py',
    'integration_tests/qt/test_qt_say_all_styles.py',
    'integration_tests/qt/test_qt_text_view.py',
    'integration_tests/qt/test_qt_toolbar.py',
    'integration_tests/qt/test_qt_typing_echo.py',
    'integration_tests/qt/test_qt_widget_notebook.py',
  ],
  'terminal': [
    'integration_tests/terminal/test_caret_selection_terminal.py',
    'integration_tests/terminal/test_terminal_braille.py',
    'integration_tests/terminal/test_terminal_braille_updates.py',
    'integration_tests/terminal/test_terminal_flat_review.py',
    'integration_tests/terminal/test_terminal_focus.py',
    'integration_tests/terminal/test_terminal_history.py',
    'integration_tests/terminal/test_terminal_live_updates.py',
    'integration_tests/terminal/test_terminal_navigation.py',
    'integration_tests/terminal/test_terminal_output.py',
    'integration_tests/terminal/test_terminal_pager.py',
    'integration_tests/terminal/test_terminal_say_all.py',
    'integration_tests/terminal/test_terminal_text_attributes.py',
    'integration_tests/terminal/test_terminal_trailing_deletion.py',
    'integration_tests/terminal/test_terminal_typing.py',
  ],
  'web-content': [
    'integration_tests/web/test_web_aria_document.py',
    'integration_tests/web/test_web_article_headers.py',
    'integration_tests/web/test_web_block_context.py',
    'integration_tests/web/test_web_blockquote_line_breaks.py',
    'integration_tests/web/test_web_braille_attribute_mask.py',
    'integration_tests/web/test_web_braille_contractions.py',
    'integration_tests/web/test_web_braille_panning.py',
    'integration_tests/web/test_web_braille_selection.py',
    'integration_tests/web/test_web_canvas_fallback.py',
    'integration_tests/web/test_web_caret_selection.py',
    'integration_tests/web/test_web_caret_text_navigation.py',
    'integration_tests/web/test_web_code_block.py',
    'integration_tests/web/test_web_code_block_multiline.py',
    'integration_tests/web/test_web_colored_blocks.py',
    'integration_tests/web/test_web_cssed_brokenness.py',
    'integration_tests/web/test_web_current.py',
    'integration_tests/web/test_web_custom_wrappers.py',
    'integration_tests/web/test_web_document_switch.py',
    'integration_tests/web/test_web_dpub.py',
    'integration_tests/web/test_web_emoji_links.py',
    'integration_tests/web/test_web_emoji_offset_skew.py',
    'integration_tests/web/test_web_feed.py',
    'integration_tests/web/test_web_flat_review.py',
    'integration_tests/web/test_web_flat_review_shrink.py',
    'integration_tests/web/test_web_flex_header.py',
    'integration_tests/web/test_web_form_label.py',
    'integration_tests/web/test_web_headings.py',
    'integration_tests/web/test_web_hidden_content.py',
    'integration_tests/web/test_web_iframes.py',
    'integration_tests/web/test_web_image_descendants.py',
    'integration_tests/web/test_web_image_link.py',
    'integration_tests/web/test_web_images.py',
    'integration_tests/web/test_web_inaccessible_app.py',
    'integration_tests/web/test_web_inline_code.py',
    'integration_tests/web/test_web_inline_code_wrapped.py',
    'integration_tests/web/test_web_inline_landmarks.py',
    'integration_tests/web/test_web_inline_list.py',
    'integration_tests/web/test_web_inline_list_wrap.py',
    'integration_tests/web/test_web_item_lists.py',
    'integration_tests/web/test_web_landmarks.py',
    'integration_tests/web/test_web_language_switching.py',
    'integration_tests/web/test_web_large_headings.py',
    'integration_tests/web/test_web_large_paragraphs.py',
    'integration_tests/web/test_web_line_breaks.py',
    'integration_tests/web/test_web_link_starts_line.py',
    'integration_tests/web/test_web_list_positions.py',
    'integration_tests/web/test_web_list_replacement.py',
    'integration_tests/web/test_web_list_scroll.py',
    'integration_tests/web/test_web_lists.py',
    'integration_tests/web/test_web_math.py',
    'integration_tests/web/test_web_math_document_edges.py',
    'integration_tests/web/test_web_mixed_line_heights.py',
    'integration_tests/web/test_web_mixed_lists.py',
    'integration_tests/web/test_web_multi_line_content.py',
    'integration_tests/web/test_web_native_character_selection.py',
    'integration_tests/web/test_web_native_line_selection.py',
    'integration_tests/web/test_web_native_word_selection.py',
    'integration_tests/web/test_web_navigation.py',
    'integration_tests/web/test_web_nested_blockquotes.py',
    'integration_tests/web/test_web_nested_headings.py',
    'integration_tests/web/test_web_nested_link_text.py',
    'integration_tests/web/test_web_page_up_down.py',
    'integration_tests/web/test_web_plain_text.py',
    'integration_tests/web/test_web_preformatted_blank_lines.py',
    'integration_tests/web/test_web_radio_button_lines.py',
    'integration_tests/web/test_web_redundant_content.py',
    'integration_tests/web/test_web_region_headings.py',
    'integration_tests/web/test_web_removed_child_recovery.py',
    'integration_tests/web/test_web_routing_keys.py',
    'integration_tests/web/test_web_same_page_links.py',
    'integration_tests/web/test_web_say_all_details.py',
    'integration_tests/web/test_web_say_all_expansion.py',
    'integration_tests/web/test_web_say_all_focus_replacement.py',
    'integration_tests/web/test_web_say_all_repeated.py',
    'integration_tests/web/test_web_say_all_wrapped_text.py',
    'integration_tests/web/test_web_say_selected_text.py',
    'integration_tests/web/test_web_selection.py',
    'integration_tests/web/test_web_sister_projects.py',
    'integration_tests/web/test_web_sister_projects_2.py',
    'integration_tests/web/test_web_spoken_roles.py',
    'integration_tests/web/test_web_structural_navigation.py',
    'integration_tests/web/test_web_table_block_cells.py',
    'integration_tests/web/test_web_table_declared_size.py',
    'integration_tests/web/test_web_table_missing_cells.py',
    'integration_tests/web/test_web_table_navigation.py',
    'integration_tests/web/test_web_temporary_aria_hidden.py',
    'integration_tests/web/test_web_text_attributes.py',
    'integration_tests/web/test_web_uppercase.py',
    'integration_tests/web/test_web_useless_images.py',
    'integration_tests/web/test_web_visited_link.py',
    'integration_tests/web/test_web_weird_headings.py',
    'integration_tests/web/test_web_word_boundaries.py',
    'integration_tests/web/test_web_wrapped_link.py',
    'integration_tests/web/test_web_wrapping_text.py',
  ],
  'web-interactive': [
    'integration_tests/web/test_web_accordion.py',
    'integration_tests/web/test_web_actions_list.py',
    'integration_tests/web/test_web_address_bar.py',
    'integration_tests/web/test_web_alert.py',
    'integration_tests/web/test_web_app_nested_documents.py',
    'integration_tests/web/test_web_aria_application.py',
    'integration_tests/web/test_web_aria_spinbutton.py',
    'integration_tests/web/test_web_autocomplete.py',
    'integration_tests/web/test_web_autocomplete_inline.py',
    'integration_tests/web/test_web_braille_label_selection.py',
    'integration_tests/web/test_web_buttons.py',
    'integration_tests/web/test_web_click_actions.py',
    'integration_tests/web/test_web_clipboard.py',
    'integration_tests/web/test_web_combo_box.py',
    'integration_tests/web/test_web_contenteditable_replacement.py',
    'integration_tests/web/test_web_contenteditable_replacement_button.py',
    'integration_tests/web/test_web_context_menu.py',
    'integration_tests/web/test_web_data_grid.py',
    'integration_tests/web/test_web_dialogs.py',
    'integration_tests/web/test_web_disclosure.py',
    'integration_tests/web/test_web_dynamic_content.py',
    'integration_tests/web/test_web_editable_boundaries.py',
    'integration_tests/web/test_web_editable_embedded.py',
    'integration_tests/web/test_web_editable_embedded_selection.py',
    'integration_tests/web/test_web_editable_focus.py',
    'integration_tests/web/test_web_editing.py',
    'integration_tests/web/test_web_field_states.py',
    'integration_tests/web/test_web_focus_after_removal.py',
    'integration_tests/web/test_web_focus_mutations.py',
    'integration_tests/web/test_web_form_fields.py',
    'integration_tests/web/test_web_form_fields_navigation.py',
    'integration_tests/web/test_web_form_state_changes.py',
    'integration_tests/web/test_web_grid_navigation.py',
    'integration_tests/web/test_web_grid_selection.py',
    'integration_tests/web/test_web_label_inference.py',
    'integration_tests/web/test_web_listbox.py',
    'integration_tests/web/test_web_live_regions.py',
    'integration_tests/web/test_web_menu_button.py',
    'integration_tests/web/test_web_menubar.py',
    'integration_tests/web/test_web_mode_switching.py',
    'integration_tests/web/test_web_multithumb_slider.py',
    'integration_tests/web/test_web_offscreen_labels.py',
    'integration_tests/web/test_web_option_removal.py',
    'integration_tests/web/test_web_pain_slider.py',
    'integration_tests/web/test_web_pain_slider_no_valuenow.py',
    'integration_tests/web/test_web_progress_updates.py',
    'integration_tests/web/test_web_range_widgets.py',
    'integration_tests/web/test_web_sortable_table.py',
    'integration_tests/web/test_web_switch.py',
    'integration_tests/web/test_web_table_label_inference.py',
    'integration_tests/web/test_web_tabs.py',
    'integration_tests/web/test_web_toolbar.py',
    'integration_tests/web/test_web_tree.py',
    'integration_tests/web/test_web_treegrid.py',
    'integration_tests/web/test_web_tri_state_checkbox.py',
    'integration_tests/web/test_web_widget_boundaries.py',
    'integration_tests/web/test_web_window_splitter.py',
  ],
}
integration_wrapper = configure_file(
  input: 'integration_test_wrapper.py.in',
  output: 'integration_test_wrapper.py',
  configuration: {
    'PYTHON': python.full_path(),
    'prefix': get_option('prefix'),
  },
)

test_timeouts = {
  'test_caja': 300,
  'test_calc_merged_cells': 540,
  'test_calc_navigation': 420,
  'test_caret_selection': 240,
  'test_native_navigation': 180,
  'test_native_selection': 180,
  'test_writer_braille': 240,
  'test_writer_caret_navigation': 180,
  'test_writer_language_switching': 180,
  'test_writer_merged_cells': 420,
  'test_writer_page_reading': 180,
  'test_writer_structural_navigation': 180,
  'test_writer_text_attributes': 300,
  'test_dolphin': 300,
  'test_nautilus': 300,
  'test_web_clipboard': 180,
  'test_gsettings': 30,
  'test_preferences': 180,
  'test_preferences_extensions': 480,
  'test_preferences_keybindings': 180,
  'test_preferences_profiles': 480,
  'test_preferences_pronunciation': 180,
  'test_preferences_subpages': 180,
  'test_web_word_boundaries': 180,
  'test_gtk_caret_navigation_word_boundaries': 180,
  'test_web_form_fields_navigation': 180,
  'test_web_text_attributes': 300,
  # Thorough character-nav coverage exceeds the shared 120s cap; give it room.
  'test_web_emoji_offset_skew': 300,
  # A full character walk down the page and back up also exceeds the shared 120s cap.
  'test_web_native_character_selection': 360,
}

foreach group, test_files : orca_integration_tests
  variants = [group]
  is_web = group in ['web-content', 'web-interactive']
  if is_web
    variants = ['chromium', 'gecko']
  elif group == 'pdf'
    variants = ['atril', 'papers']
  elif group == 'terminal'
    variants = ['gtk3-terminal', 'gtk4-terminal', 'konsole-terminal']
  elif group == 'gtk'
    variants = ['gtk3', 'gtk4']
  elif group == 'qt'
    variants = ['qt5', 'qt6']
  endif
  foreach variant : variants
    app_args = []
    suffix = ''
    if is_web
      app_args = ['--user-agent=' + variant]
      suffix = variant == 'gecko' ? '_gecko' : ''
    elif group == 'pdf'
      app_args = ['--pdf-viewer=' + variant]
      suffix = '_' + variant
    elif group == 'terminal'
      toolkit = variant.split('-')[0]
      app_args = ['--terminal-toolkit=' + toolkit]
      suffix = toolkit == 'gtk3' ? '' : '_' + toolkit
    elif group == 'gtk'
      app_args = ['--gtk-toolkit=' + variant]
      suffix = variant == 'gtk4' ? '_gtk4' : ''
    elif group == 'qt'
      app_args = ['--qt-toolkit=' + variant]
      suffix = variant == 'qt5' ? '_qt5' : ''
    endif
    suites = ['integration', variant]
    if is_web
      suites += ['web']
    endif
    if group in ['calc', 'pdf', 'writer']
      suites += ['document']
    endif
    if group in ['caja', 'dolphin', 'nautilus']
      suites += ['file-manager']
    endif
    if group != variant
      suites += [group]
    endif
    foreach test_file : test_files
      test_name = test_file.split('/')[-1].split('.')[0]
      if variant == 'gtk4' and test_name in ['test_gtk_combo_box', 'test_gtk_entry_completion', 'test_gtk_hidden_widgets']
        continue
      endif
      if variant == 'qt5' and test_name == 'test_qt_progress'
        continue
      endif
      # These fixtures embed VTE widgets.
      if variant == 'konsole-terminal' and test_name in [
        'test_terminal_focus', 'test_terminal_braille_updates', 'test_terminal_trailing_deletion',
      ]
        continue
      endif
      test_suites = suites
      if variant == 'gtk3' and test_name == 'test_gtk_mouse_presenter_commands'
        test_suites += ['core']
      endif
      is_gsettings = test_name == 'test_gsettings'
      test_timeout = test_timeouts.get(test_name, 120)
      test(
        test_name + suffix,
        is_gsettings ? python : integration_wrapper,
        args: is_gsettings ? ['-m', 'tests.integration_retry', files(test_file)] : [files(test_file)] + app_args,
        env: test_env,
        suite: test_suites,
        timeout: test_timeout,
        is_parallel: is_gsettings,
      )
    endforeach
  endforeach
endforeach

# The integration tests are a work in progress; run them with `meson test --suite integration`.
add_test_setup(
  'default',
  is_default: true,
  exclude_suites: ['integration'],
)
