"""API for calendar export."""

from http import HTTPStatus
from datetime import datetime, timedelta, timezone
from homeassistant.util import dt as dt_util
import pytz
import uuid

from homeassistant.components.calendar import CalendarEntity, DOMAIN as CALENDAR_DOMAIN
from homeassistant.components.todo import (
    TodoListEntity,
    DOMAIN as TODO_DOMAIN,
)
from homeassistant.components import http

from icalendar import Calendar, Event, Todo
from aiohttp import web


class CalendarExportAPI(http.HomeAssistantView):
    """View to export calendar in ICS format."""

    url = "/api/calendars/{entity_id}/export.ics"
    name = "api:calendars:ics"
    requires_auth = False

    async def get(self, request: web.Request, entity_id: str):
        """Handle GET requests to export calendar in ICS format."""
        hass = request.app[http.KEY_HASS]

        if not (
            entity := hass.data[CALENDAR_DOMAIN].get_entity(entity_id)
        ) or not isinstance(entity, CalendarEntity):
            return web.Response(status=HTTPStatus.BAD_REQUEST)

        if not isinstance(entity, CalendarEntity):
            return web.Response(status=HTTPStatus.BAD_REQUEST)

        # Generate ICS data
        cal = Calendar()
        cal["X-WR-CALNAME"] = entity.name
        cal["PRODID"] = "-//Home Assistant//Calendar Export//EN"

        tz = dt_util.get_default_time_zone()

        events = await entity.async_get_events(
            hass,
            datetime.now(tz=tz) - timedelta(days=365),
            datetime.now(tz=tz) + timedelta(days=365),
        )

        for event in events:
            e = Event()
            
            # --- 1. UID FIX (Keep this) ---
            if event.uid:
                e.add("uid", event.uid)
            else:
                unique_string = f"{event.summary}-{event.start}"
                generated_uid = str(uuid.uuid5(uuid.NAMESPACE_DNS, unique_string))
                e.add("uid", generated_uid)

            # --- 2. TIMEZONE FIX (Convert to UTC) ---
            # Google Calendar prefers UTC ('Z' suffix) over undefined TZIDs
            if isinstance(event.start, datetime):
                # Convert to UTC
                e.add("dtstart", event.start.astimezone(timezone.utc))
            else:
                # All-day events (date objects) don't need conversion
                e.add("dtstart", event.start)

            if isinstance(event.end, datetime):
                e.add("dtend", event.end.astimezone(timezone.utc))
            else:
                e.add("dtend", event.end)

            # --- Standard Fields ---
            e.add("summary", event.summary)
            if event.description:
                e.add("description", event.description)
            if event.location:
                e.add("location", event.location)
            
            cal.add_component(e)


        ics = cal.to_ical().decode("utf-8")

        # Return ICS data as response
        response = web.Response(
            status=HTTPStatus.OK,
            body=ics,
            headers={"Content-Type": "text/calendar"},
        )
        return response


class TodoListExportAPI(http.HomeAssistantView):
    """View to export todo list in ICS format."""

    url = "/api/todo/{entity_id}/export.ics"
    name = "api:todo:ics"
    requires_auth = False

    async def get(self, request: web.Request, entity_id: str):
        """Handle GET requests to export todo list in ICS format."""
        hass = request.app[http.KEY_HASS]

        if not (entity := hass.data[TODO_DOMAIN].get_entity(entity_id)):
            return web.Response(status=HTTPStatus.BAD_REQUEST)

        if not isinstance(entity, TodoListEntity):
            return web.Response(status=HTTPStatus.BAD_REQUEST)

        # Generate ICS data
        todo = Calendar()
        todo["X-WR-CALNAME"] = entity.name
        todo["PRODID"] = "-//Home Assistant//Todo List Export//EN"

        todos = entity.todo_items

        for todo_item in todos:
            t = Todo()
            t.add("uid", todo_item.uid)
            t.add("summary", todo_item.summary)
            if todo_item.due:
                t.add("due", todo_item.due)
            if todo_item.description:
                t.add("description", todo_item.description)
            if todo_item.status:
                t.add("status", todo_item.status.value)
            todo.add_component(t)

        ics = todo.to_ical().decode("utf-8")

        # Return ICS data as response
        response = web.Response(
            status=HTTPStatus.OK,
            body=ics,
            headers={"Content-Type": "text/calendar"},
        )
        return response
