# Noticeboard

The front door until the [platform app](../../docs/roadmap/platform-app-and-front-door.md) replaces it. It forwards each owner Note that is not about a Project to the app named by `route_to` in `[apps.noticeboard]`, and tells the owner when a restart's update fails.

It is fixed code with no Sessions, so the owner's Notes do not depend on an agent being available. It refuses to start unless `route_to` names another installed app.
