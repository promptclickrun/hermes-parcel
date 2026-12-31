"""Parcel deliveries for Hermes."""
from __future__ import annotations

from typing import Literal

from hermes_sdk import CommandContext, Plugin, ToolCall, ToolParams
from pydantic import Field

from . import tools
from .client import ENV_KEY, ParcelClient

plugin = Plugin()


def _client(ctx: ToolCall | CommandContext) -> ParcelClient:
    services = ctx.services
    return ParcelClient(data_dir=services.data_dir, key_resolver=lambda: services.secrets.get(ENV_KEY))


class ParcelParams(ToolParams):
    # Legacy callers may supply extra fields. Never forward them to Parcel.
    model_config = {"extra": "ignore"}


class Deliveries(ParcelParams):
    filter: Literal["active", "recent"] = Field(default_factory=lambda: "active", description="'active' (default): deliveries still on the way. 'recent': also recently delivered ones.")
    tracking_number: str = Field(default_factory=str, description='Optional: return only the delivery with this tracking number.')
    include_events: bool = Field(default_factory=bool, description='Include the full event history (up to 25 events per delivery). Default false: only the latest event.')
    refresh: bool = Field(default_factory=bool, description="Skip the 10-minute cache. Spends one of Parcel's 20 hourly reads.")


@plugin.tool(toolset="parcel", emoji="📦", requires_env=(ENV_KEY,))
def parcel_deliveries(ctx: ToolCall, args: Deliveries) -> str:
    """List the user's package deliveries from the Parcel app (parcelapp.net): status, expected delivery date, and the latest tracking events. Use for 'where's my package', 'what's arriving today', or before adding a delivery to check it isn't already tracked. Parcel allows only 20 reads an hour, so results are cached for 10 minutes; set refresh only when the user explicitly wants the newest data. Parcel's server refreshes tracking on its own schedule, so refreshing more often never makes data fresher."""
    return tools.handle_deliveries(_client(ctx), args.model_dump(exclude_unset=True))


class Add(ParcelParams):
    tracking_number: str = Field(description='The tracking number.')
    carrier_code: str = Field(description="Parcel carrier code, e.g. 'ups', 'usps', 'fedex', 'amzlus' (Amazon US), 'dhl'. 'pholder' adds a placeholder delivery.")
    description: str = Field(description="Short label shown in Parcel, e.g. 'Birthday gift for Sam'.")
    postcode: str = Field(default_factory=str, description='Destination postcode, only for carriers that require one.')
    email: str = Field(default_factory=str, description='Order email, only for services that require one (e.g. Apple Store).')
    language: str = Field(default_factory=str, description='Two-letter language code for tracking text, if the carrier supports it.')
    send_push_confirmation: bool = Field(default_factory=bool, description='Have Parcel send a push notification once the delivery is added.')


@plugin.tool(toolset="parcel", emoji="➕", requires_env=(ENV_KEY,))
def parcel_add_delivery(ctx: ToolCall, args: Add) -> str:
    """Add a delivery to the user's Parcel app so Parcel tracks it. Only call this when the user asks to track a specific package. Parcel allows 20 adds a day, failed ones included, so get the carrier right first: use parcel_carriers to find the carrier code, and ask the user when the carrier is unclear. New deliveries show 'No data available' until Parcel's server first updates them."""
    return tools.handle_add(_client(ctx), args.model_dump(exclude_unset=True))


class Carriers(ParcelParams):
    query: str = Field(description='Carrier name or code to look for.')


@plugin.tool(toolset="parcel", emoji="🚚")
def parcel_carriers(ctx: ToolCall, args: Carriers) -> str:
    """Search Parcel's supported carriers to find the carrier_code for parcel_add_delivery. Matches by code or name (e.g. 'amazon', 'royal mail', 'dhl'). Doesn't use the API key or any rate limit."""
    return tools.handle_carriers(_client(ctx), args.model_dump(exclude_unset=True))


@plugin.command("parcel", description="Show deliveries on the way (Parcel)", args_hint="[recent]")
def _slash_parcel(ctx: CommandContext, raw_args: str) -> str:
    mode = "recent" if (raw_args or "").strip().lower() == "recent" else "active"
    return tools.format_for_command(tools.handle_deliveries(_client(ctx), {"filter": mode}))


plugin.skill("deliveries", "skills/deliveries/SKILL.md",
             description="How to answer delivery questions and add packages with Parcel.")
