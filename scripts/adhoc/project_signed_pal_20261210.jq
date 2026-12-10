# Project one signed PAL field from a private panel provenance roster for an
# extract-metadata canary (#29, 2026-12-10). Supply the exact kit with --arg kit.
first(.records[].panels[]
      | select(.attributed_panel == $kit)
      | .instances[].fields[]
      | select(.field == "PAL" and (.raw == "+" or .raw == "-"))
      | [{"Physiology and metabolism": {($kit): {"PAL": .raw}}}])
// error("No signed PAL field for the requested kit")
