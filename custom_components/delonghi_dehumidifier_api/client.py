"""Module providing a client for interacting with the DeLonghi dehumidifier API."""

import asyncio
import base64
import json
import logging
import time
import urllib.parse
from collections.abc import Callable, Iterable, Iterator
from contextlib import AbstractAsyncContextManager, nullcontext
from datetime import datetime
from enum import Enum
from http import HTTPStatus
from typing import Final, TypeGuard
from uuid import uuid4

import aiohttp
from homeassistant.exceptions import HomeAssistantError

from .action_refresh import ActionRefresh
from .const import DOMAIN, REAL_FEEL_ACTIVATION_PAYLOAD, REAL_FEEL_DEACTIVATION_PAYLOAD
from .humidifier_commands import HumidifierCommands
from .status_report import StatusReader, StatusReport

# API Docs: https://docs.aylanetworks.com/reference

# Thanks to https://github.com/duckwc/ECAMpy for the code to token conversion

SDK_BUILD = 16650

API_KEY = "3_e5qn7USZK-QtsIso1wCelqUKAK_IVEsYshRIssQ-X-k55haiZXmKWDHDRul2e5Y2"
CLIENT_ID = "1S8q1WJEs-emOB43Z0-66WnL"
CLIENT_SECRET = "lmnceiD0B-4KPNN5ZS6WuWU70j9V5BCuSlz2OPsvHkyLryhMkJkPvKsivfTq3RfNYj8GpCELtOBvhaDIzKcBtg"
AUTHORIZATION_HEADER = (
    "Basic " + base64.b64encode(f"{CLIENT_ID}:{CLIENT_SECRET}".encode()).decode()
)
APP_ID = "DeLonghiComfort2-mw-id"
APP_SECRET = "DeLonghiComfort2-Yg4miiqiNcf0Or-EhJwRh7ACfBY"

BROWSER_USER_AGENT = "Mozilla/5.0 (iPhone; CPU iPhone OS 13_3 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) CriOS/79.0.3945.73 Mobile/15E148 Safari/604.1"
TOKEN_USER_AGENT = "DeLonghiComfort/3 CFNetwork/1568.300.101 Darwin/24.2.0"
API_USER_AGENT = "DeLonghiComfort/5.1.1 (iPhone; iOS 18.2; Scale/3.00)"

LANGUAGES = {
    "en": "GB",
    "pt": "PT",
    "en-ca": "CA",
    "fr-ca": "CA",
    "es-mx": "MX",
    "es-co": "CO",
    "es-pe": "PE",
    "en-us": "US",
    "pt-br": "BR",
    "es-cl": "CL",
    "en-za": "ZA",
    "es": "ES",
    "fr": "FR",
    "lu": "LU",
    "nl": "NL",
    "my": "MY",
    "fr-be": "BE",
    "nl-inf": "BE",
    "de": "DE",
    "fr-ch": "CH",
    "de-inf": "CH",
    "it": "IT",
    "mt-mt": "MT",
    "en-mt": "MT",
    "hr": "HR",
    "sr": "RS",
    "sl": "SI",
    "br": "BG",
    "el": "GR",
    "ro": "RO",
    "tr": "TR",
    "cs": "CZ",
    "sk": "SK",
    "hu": "HU",
    "de-at": "AT",
    "uk": "UA",
    "sv": "SE",
    "fi": "FI",
    "no": "NO",
    "da": "DK",
    "pl": "PL",
    "et-ee": "EE",
    "lt-lt": "LT",
    "lv-lv": "LV",
    "en-ae": "AE",
    "ar-ae": "AE",
    "en-sg": "SG",
    "en-my": "MY",
    "en-au": "AU",
    "en-nz": "NZ",
    "ja": "JP",
    "ko": "KR",
    "en-kh": "KH",
    "en-hk": "HK",
    "en-bd": "BD",
    "en-th": "TH",
    "th": "TH",
    "es-ar": "AR",
    "ar-eg": "EG",
    "en-eg": "EG",
    "en-in": "IN",
    "en-ir": "IR",
    "fa": "IR",
    "en-il": "IL",
    "en-sa": "SA",
    "ar-sa": "SA",
    "en-ie": "IE",
    "en-id": "ID",
    "en-ph": "PH",
    "zh-tw": "TW",
    "en-om": "OM",
    "en-qa": "QA",
    "en-bh": "BH",
    "en-kw": "KW",
    "vi": "VN",
}

LANGUAGE_COMMS_KEYS = {
    "CA": "profiledCommunicationCA",
    "MX": "profiledCommunicationMXCO",
    "CO": "profiledCommunicationMXCO",
    "US": "profiledCommunicationUS",
    "BR": "profiledCommunicationBR",
    "CL": "profiledCommunicationCL",
    "AR": "profiledCommunicationCL",
    "PE": "profiledCommunicationCL",
    "ZA": "profiledCommunicationZA",
    "PT": "profiledCommunicationPT",
    "ES": "profiledCommunicationES",
    "GB": "profiledCommunicationGB",
    "IE": "profiledCommunicationGB",
    "FR": "profiledCommunicationFR",
    "NL": "profiledCommunicationNL",
    "BE": "profiledCommunicationBE",
    "LU": "profiledCommunicationBE",
    "DE": "profiledCommunicationDE",
    "CH": "profiledCommunicationCH",
    "IT": "profiledCommunicationIT",
    "MT": "profiledCommunicationHRRSSIBG",
    "HR": "profiledCommunicationHRRSSIBG",
    "RS": "profiledCommunicationHRRSSIBG",
    "SI": "profiledCommunicationHRRSSIBG",
    "BG": "profiledCommunicationHRRSSIBG",
    "GR": "profiledCommunicationGR",
    "RO": "profiledCommunicationRO",
    "TR": "profiledCommunicationTR",
    "CZ": "profiledCommunicationCZSKHU",
    "SK": "profiledCommunicationCZSKHU",
    "HU": "profiledCommunicationCZSKHU",
    "AT": "profiledCommunicationAT",
    "UA": "profiledCommunicationUA",
    "SE": "profiledCommunicationSEFINODK",
    "FI": "profiledCommunicationSEFINODK",
    "NO": "profiledCommunicationSEFINODK",
    "DK": "profiledCommunicationSEFINODK",
    "PL": "profiledCommunicationPLEELTLV",
    "EE": "profiledCommunicationPLEELTLV",
    "LT": "profiledCommunicationPLEELTLV",
    "LV": "profiledCommunicationPLEELTLV",
    "AE": "profiledCommunicationAE",
    "EG": "profiledCommunicationAE",
    "IN": "profiledCommunicationAE",
    "IR": "profiledCommunicationAE",
    "IL": "profiledCommunicationAE",
    "SA": "profiledCommunicationAE",
    "OM": "profiledCommunicationAE",
    "QA": "profiledCommunicationAE",
    "BH": "profiledCommunicationAE",
    "KW": "profiledCommunicationAE",
    "SG": "profiledCommunicationSG",
    "MY": "profiledCommunicationMY",
    "AU": "profiledCommunicationAU",
    "NZ": "profiledCommunicationNZ",
    "JP": "profiledCommunicationJP",
    "KR": "profiledCommunicationKR",
    "KH": "profiledCommunicationHKBDKHTH",
    "HK": "profiledCommunicationHKBDKHTH",
    "BD": "profiledCommunicationHKBDKHTH",
    "TH": "profiledCommunicationHKBDKHTH",
    "ID": "profiledCommunicationHKBDKHTH",
    "PH": "profiledCommunicationHKBDKHTH",
    "TW": "profiledCommunicationHKBDKHTH",
    "VN": "profiledCommunicationHKBDKHTH",
}

LANGUAGE_COUNTRIES = {
    "en": "United Kingdom",
    "pt": "Portugal",
    "en-ca": "Canada",
    "fr-ca": "Canada",
    "es-mx": "Mexico",
    "es-co": "Colombia",
    "es-pe": "Peru",
    "en-us": "United States",
    "pt-br": "Brazil",
    "es-cl": "Chile",
    "en-za": "South Africa",
    "es": "Spain",
    "fr": "France",
    "lu": "Luxembourg",
    "nl": "Netherlands",
    "my": "Malaysia",
    "fr-be": "Belgium",
    "nl-inf": "Belgium",
    "de": "Germany",
    "fr-ch": "Switzerland",
    "de-inf": "Switzerland",
    "it": "Italy",
    "mt-mt": "Malta",
    "en-mt": "Malta",
    "hr": "Croatia",
    "sr": "Serbia",
    "sl": "Slovenia",
    "br": "Bulgaria",
    "el": "Greece",
    "ro": "Romania",
    "tr": "Turkey",
    "cs": "Czechia",
    "sk": "Slovakia",
    "hu": "Hungary",
    "de-at": "Austria",
    "uk": "Ukraine",
    "sv": "Sweden",
    "fi": "Finland",
    "no": "Norway",
    "da": "Denmark",
    "pl": "Poland",
    "et-ee": "Estonia",
    "lt-lt": "Lithuania",
    "lv-lv": "Latvia",
    "en-ae": "United Arab Emirates",
    "ar-ae": "United Arab Emirates",
    "en-sg": "Singapore",
    "en-my": "Malaysia",
    "en-au": "Australia",
    "en-nz": "New Zealand",
    "ja": "Japan",
    "ko": "South Korea",
    "en-kh": "Cambodia",
    "en-hk": "Hong Kong",
    "en-bd": "Bangladesh",
    "en-th": "Thailand",
    "th": "Thailand",
    "es-ar": "Argentina",
    "ar-eg": "Egypt",
    "en-eg": "Egypt",
    "en-in": "India",
    "en-ir": "Iran",
    "fa": "Iran",
    "en-il": "Israel",
    "en-sa": "Saudi Arabia",
    "ar-sa": "Saudi Arabia",
    "en-ie": "Ireland",
    "en-id": "Indonesia",
    "en-ph": "Philippines",
    "zh-tw": "Taiwan",
    "en-om": "Oman",
    "en-qa": "Qatar",
    "en-bh": "Bahrain",
    "en-kw": "Kuwait",
    "vi": "Vietnam",
}


class Status(Enum):
    """Enum representing the status of the DeLonghi dehumidifier.

    Attributes:
      ON (int): The dehumidifier is turned on.
      OFF (int): The dehumidifier is turned off.

    """

    ON = 1
    OFF = 2


STATUS_BY_VALUE: Final[dict[int | None, Status]] = {
    status.value: status for status in Status
}
STATUS_ALARM: Final = "ALARM"
_ALARM_ACTIVE: Final = 3
_ALARM_DEFROSTING: Final = 4
_ALARM_MODEL: Final = "DDSX220"


class Mode(Enum):
    """Enum representing the status of the DeLonghi dehumidifier.

    Attributes:
      ON (int): The dehumidifier is turned on.
      OFF (int): The dehumidifier is turned off.

    """

    DEHUMIDIFY = 1
    DRY_CLOTHES = 2
    PURIFIER = 3
    REAL_FEEL = 100


MODE_BY_NAME: Final = {mode.name: mode for mode in Mode}
MODE_BY_VALUE: Final[dict[int | None, Mode]] = {mode.value: mode for mode in Mode}


class OffOnStatus(Enum):
    """Enum representing status of certain features (ie: eco and swing) of the DeLonghi dehumidifier.

    Attributes:
      OFF (int): The feature is turned off.
      ON (int): The feature is turned on.

    """

    OFF = 0
    ON = 1


OFF_ON_STATUS_BY_VALUE: Final[dict[int | None, OffOnStatus]] = {
    status.value: status for status in OffOnStatus
}


class FilterStatus(Enum):
    """Represents the status of a filter.

    Attributes:
        GOOD (int): The filter is in good condition.
        NEEDS_REPLACEMENT (int): The filter needs to be replaced.

    """

    GOOD = 1
    NEEDS_REPLACEMENT = 2


FILTER_STATUS_BY_VALUE: Final[dict[int | None, FilterStatus]] = {
    status.value: status for status in FilterStatus
}

_LOGGER = logging.getLogger(__name__)
_HTTP_SERVER_ERROR_LIMIT = 600

# Successful reads can take almost 30 seconds. A read must still end before the
# next one-minute poll, including its retry and any token renewal.
READ_DEADLINE = 55
SIGN_IN_DEADLINE = 120
_FIRST_READ_TIMEOUT = aiohttp.ClientTimeout(total=READ_DEADLINE, sock_connect=10)
_LAST_READ_TIMEOUT = aiohttp.ClientTimeout(total=READ_DEADLINE, sock_connect=30)
# Avoid a refresh on every poll when the cloud also rejects new tokens.
TOKEN_RENEWAL_PAUSE = 300
_COMMAND_TIMEOUT = aiohttp.ClientTimeout(total=60, sock_connect=30)


class InvalidCredentialsError(HomeAssistantError):
    """The provider rejected the account credentials."""


class CloudPermissionDeniedError(HomeAssistantError):
    """The account cannot perform a cloud request on the selected appliance."""

    def __init__(self) -> None:
        super().__init__(
            "The DeLonghi account does not have permission for this request (HTTP 403)",
            translation_domain=DOMAIN,
            translation_key="cloud_permission_denied",
        )


class TransientCloudError(HomeAssistantError):
    """The cloud service is temporarily unavailable or rate limiting requests."""


class CloudHTTPError(HomeAssistantError):
    """A rejected cloud request whose numeric HTTP status is safe to report."""

    def __init__(self, status: int) -> None:
        self.status = status
        super().__init__(f"DeLonghi API request failed (HTTP {status})")


class _TokenRejectedError(CloudHTTPError):
    """The cloud rejected an access token before its stated expiry."""

    def __init__(self, token: str) -> None:
        self.token = token
        super().__init__(HTTPStatus.UNAUTHORIZED.value)


class TransientHTTPError(CloudHTTPError, TransientCloudError):
    """A retryable HTTP status from the cloud."""


def _raise_for_transient_response(response: aiohttp.ClientResponse) -> None:
    """Release and classify a temporary response without exposing its contents."""
    if (
        response.status == HTTPStatus.TOO_MANY_REQUESTS
        or HTTPStatus.INTERNAL_SERVER_ERROR
        <= response.status
        < _HTTP_SERVER_ERROR_LIMIT
    ):
        response.release()
        raise TransientHTTPError(response.status)


class InvalidDeviceListError(HomeAssistantError):
    """The provider returned an unusable device list."""


class NoDevicesError(HomeAssistantError):
    """The account has no associated devices."""


class InvalidNumericStateError(HomeAssistantError):
    """A cloud property cannot be interpreted as an integer state."""


def is_poll_connection_error(error: Exception) -> bool:
    """Identify shared cloud failures independently of individual property values."""
    return isinstance(
        error, (aiohttp.ClientError, TimeoutError, HomeAssistantError)
    ) and not isinstance(error, (InvalidCredentialsError, InvalidNumericStateError))


def _safe_property_error(error: Exception) -> Exception:
    """Keep retry semantics without retaining private details in a shared task's result."""
    message = "Unable to read DeLonghi cloud device data"
    if (
        isinstance(error, CloudHTTPError)
        and type(error.status) is int
        and 100 <= error.status < _HTTP_SERVER_ERROR_LIMIT
    ):
        kind = (
            TransientHTTPError
            if isinstance(error, TransientCloudError)
            else CloudHTTPError
        )
        return kind(error.status)
    if isinstance(error, TimeoutError):
        return TimeoutError(message)
    if isinstance(error, aiohttp.ClientError):
        return aiohttp.ClientConnectionError(message)
    if isinstance(error, TransientCloudError):
        return TransientCloudError(message)
    if isinstance(error, CloudPermissionDeniedError):
        return CloudPermissionDeniedError()
    return HomeAssistantError(message)


def parse_integer_state(value: object) -> int | None:
    """Parse supported cloud integer values without exposing invalid data."""
    if value is None:
        return None
    if type(value) is int:
        return value
    if type(value) is float and value.is_integer():
        return int(value)
    if type(value) is str:
        try:
            return int(value)
        except ValueError:
            pass
    raise InvalidNumericStateError("Invalid numeric cloud state") from None


def _strict_integer(value: object) -> int | None:
    """Accept only the integer type the alarm entity interprets."""
    return value if type(value) is int else None


# Whether each value observed on the tested device needs attention.
ALARM_PROBLEM_BY_STATE: Final = {
    0: False,
    _ALARM_ACTIVE: True,
    _ALARM_DEFROSTING: False,
}
_STATUS_READERS: Final = {
    "device_status": StatusReader(parse_integer_state, STATUS_BY_VALUE),
    "alarm_state": StatusReader(_strict_integer, ALARM_PROBLEM_BY_STATE),
    "filter_status": StatusReader(parse_integer_state, FILTER_STATUS_BY_VALUE),
}


def device_status_label(properties: list[object]) -> str | None:
    """Name the status, or the alarm that replaces it on the observed model.

    During a tank alarm the cloud stops reporting an ordinary status for an
    appliance that is switched on. A switched-off appliance still reports OFF.
    """
    values: dict[object, object] = {}
    for item in properties:
        if isinstance(item, dict) and isinstance(item.get("name"), str):
            values.setdefault(item["name"], item.get("value"))
    status = STATUS_BY_VALUE.get(parse_integer_state(values.get("device_status")))
    if status is not None:
        return status.name
    if (
        values.get("appliance_model") == _ALARM_MODEL
        and _strict_integer(values.get("alarm_state")) == _ALARM_ACTIVE
    ):
        return STATUS_ALARM
    return None


class DeviceNotAvailableError(HomeAssistantError):
    """The selected device is not associated with this account."""


class DeviceNotSelectedError(HomeAssistantError):
    """No verified device has been selected for this client."""


def usable_dsn(dsn: object) -> TypeGuard[str]:
    """Reject identities that cannot be safely used as a single URL path segment."""
    if not isinstance(dsn, str) or not dsn or dsn in {".", ".."} or dsn != dsn.strip():
        return False
    try:
        dsn.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return not any(ord(char) < 32 or ord(char) == 127 for char in dsn)


def property_records(items: Iterable[object]) -> Iterator[dict[str, object]]:
    """Read JSON objects from a provider list that requires records."""
    for item in items:
        if not isinstance(item, dict):
            raise TypeError("Invalid DeLonghi property record")
        yield item


def _auth_status_error(status: int) -> HomeAssistantError:
    return HomeAssistantError(
        f"Unexpected DeLonghi authentication response (HTTP {status})"
    )


def _build_risk_context() -> str:
    """Build the Gigya browser fingerprint payload required for login."""
    return json.dumps(
        {
            "b0": 4494,
            "b1": [0, 2, 2, 0],
            "b2": 2,
            "b3": [],
            "b4": 2,
            "b5": 1,
            "b6": BROWSER_USER_AGENT,
            "b7": [
                {
                    "name": "PDF Viewer",
                    "filename": "internal-pdf-viewer",
                    "length": 2,
                },
                {
                    "name": "Chrome PDF Viewer",
                    "filename": "internal-pdf-viewer",
                    "length": 2,
                },
                {
                    "name": "Chromium PDF Viewer",
                    "filename": "internal-pdf-viewer",
                    "length": 2,
                },
                {
                    "name": "Microsoft Edge PDF Viewer",
                    "filename": "internal-pdf-viewer",
                    "length": 2,
                },
                {
                    "name": "WebKit built-in PDF",
                    "filename": "internal-pdf-viewer",
                    "length": 2,
                },
            ],
            "b8": datetime.now().strftime("%H:%M:%S"),
            "b9": 0,
            "b10": {"state": "denied"},
            "b11": False,
            "b13": [5, "440|956|24", False, True],
        }
    )


async def _auth_text(
    request: AbstractAsyncContextManager[aiohttp.ClientResponse], *, step: str
) -> str:
    """Read a successful auth body without following or disclosing a redirect."""
    async with request as response:
        _LOGGER.debug("Auth step %s: HTTP %s", step, response.status)
        _raise_for_transient_response(response)
        if not 200 <= response.status < 300:
            raise _auth_status_error(response.status)
        return await response.text()


async def _login_token(
    request: AbstractAsyncContextManager[aiohttp.ClientResponse], *, step: str
) -> str:
    """Only the provider's documented credential rejection triggers reauthentication."""
    async with request as response:
        _LOGGER.debug("Auth step %s: HTTP %s", step, response.status)
        _raise_for_transient_response(response)
        if response.status not in (200, 400, 401, 403):
            raise _auth_status_error(response.status)
        data = json.loads(await response.text())
        if data.get("errorCode") == 403042:
            raise InvalidCredentialsError("DeLonghi credentials were rejected")
        if response.status != 200:
            raise _auth_status_error(response.status)
        token = data["sessionInfo"]["login_token"]
        if not isinstance(token, str) or not token:
            _LOGGER.debug("Auth step %s: missing login token", step)
            raise HomeAssistantError("Invalid DeLonghi login token")
        return token


async def _oauth_parameter(
    request: AbstractAsyncContextManager[aiohttp.ClientResponse],
    parameter: str,
    *,
    step: str,
) -> str:
    """Read one required OAuth redirect parameter, without visiting its location."""
    async with request as response:
        _LOGGER.debug("Auth step %s: HTTP %s", step, response.status)
        _raise_for_transient_response(response)
        if response.status not in (301, 302, 303, 307, 308):
            raise _auth_status_error(response.status)
        query = urllib.parse.urlsplit(response.headers.get("Location", "")).query
        values = urllib.parse.parse_qs(query, keep_blank_values=True).get(parameter, [])
        if len(values) != 1 or not values[0]:
            _LOGGER.debug(
                "Auth step %s: invalid or missing redirect parameter %s",
                step,
                parameter,
            )
            raise HomeAssistantError("Invalid DeLonghi authentication redirect")
        return values[0]


class APIClient:
    """Client for interacting with the DeLonghi dehumidifier API."""

    def __init__(
        self, session: aiohttp.ClientSession, language: str, email: str, password: str
    ) -> None:
        """Initialize."""
        self.language = language
        self.email = email
        self.password = password
        self.session = session
        self.refresh_token: str | None = None
        self.access_token: str | None = None
        self.token_expiry = time.time()
        self._token_request: asyncio.Task[str] | None = None
        self._token_waiters = 0
        self._token_renewal_paused_until = 0.0
        self._initialize_property_requests()
        self._closed = False
        self._invalid_credentials = False
        self.reauth_id = uuid4().hex
        self.on_invalid_credentials: Callable[[], None] | None = None
        self._auth_listeners: set[Callable[[], None]] = set()
        self.device_properties: list[object] | None = None
        self.device_properties_timestamp: float | None = 0.0
        self.device_properties_request_started: float | None = None
        self.device_dsn: str | None = None
        self._status_report = StatusReport(_STATUS_READERS)
        self.device_write_guard: (
            Callable[[], AbstractAsyncContextManager[None]] | None
        ) = None
        self.action_refresh = ActionRefresh(
            self.invalidate_properties, self._can_refresh_after_action
        )
        self.humidifier_commands = HumidifierCommands(
            self.invalidate_properties, self.action_refresh
        )

    def _initialize_property_requests(self) -> None:
        """Set up the shared property request and its waiter coordination."""
        self._properties_request: asyncio.Task[list[object]] | None = None
        self._properties_waiters = 0
        self._properties_available = True
        self._properties_generation = 0
        self._properties_request_generation = 0
        self._properties_idle = asyncio.Event()
        self._properties_idle.set()

    def _can_refresh_after_action(self) -> bool:
        """Avoid follow-up requests after shutdown or credential rejection."""
        return not self._closed and not self._invalid_credentials

    async def authenticate(self) -> bool:
        """Authenticate with the DeLonghi service.

        This tests the authentication process and retrieves an access token
        from the DeLonghi service. If the authentication is successful, it returns True.

        Returns:
          bool: True if authentication is successful.

        """
        access_token = await self.get_access_token()
        return not (access_token is None or access_token == "")

    async def get_product_name(self) -> str:
        """Retrieve the pretty product name defined by the user when setting up the device.

        This method fetches the properties of the product and returns the value
        associated with the "product_name" key from the first property in the list.

        Returns:
            str: The product name.

        """
        properties = await self.get_properties()
        product_name = (
            properties[0].get("product_name")
            if properties and isinstance(properties[0], dict)
            else None
        )
        if isinstance(product_name, str) and product_name.strip():
            return product_name
        return "DeLonghi Dehumidifier"

    async def get_appliance_model(self) -> str:
        """Retrieve the appliance model.

        Returns:
            str: The model of the appliance.

        """
        return await self.get_str_property("appliance_model")

    async def get_firmware_version(self) -> str:
        """Retrieve the firmware version of the device.

        Returns:
            str: The firmware version of the device.

        """
        return await self.get_str_property("firmware_version")

    async def get_hardware_version(self) -> str:
        """Retrieve the hardware version of the device.

        Returns:
            str: The hardware version of the device.

        """
        return await self.get_str_property("hardware_version")

    async def get_current_humidity(self) -> int | None:
        """Retrieve the current humidity property of the dehumidifier.

        Returns:
          int: The current humidity property value as an integer between 0 and 100.

        """
        return await self.get_int_property("current_humidity")

    async def get_humidity_setpoint(self) -> int | None:
        """Retrieve the humidity setpoint property of the dehumidifier.

        Returns:
          int: The humidity setpoint property value as an integer between 0 and 100.

        """
        return await self.get_int_property("humidity_setpoint")

    async def get_current_speed(self) -> int | None:
        """Retrieve the current speed property of the dehumidifier.

        Returns:
          int: The current speed property value as an integer.

        """
        return await self.get_int_property("current_speed")

    async def get_device_mode(self) -> Mode | None:
        """Retrieve the device mode property of the dehumidifier.

        Returns:
          int: The device mode property value as an integer.

        """
        device_mode = await self.get_int_property("device_mode")
        return MODE_BY_VALUE.get(device_mode)

    async def get_device_status_label(self) -> str | None:
        """Retrieve the status name, including an alarm that replaces it."""
        return device_status_label(await self.get_properties())

    async def get_filter_change_alarm(self) -> OffOnStatus | None:
        """Retrieve the filter change alarm property of the dehumidifier.

        Returns:
          int: The filter change alarm property value as an integer.

        """
        filter_change_alarm = await self.get_int_property("filter_change_alarm")
        return OFF_ON_STATUS_BY_VALUE.get(filter_change_alarm)

    async def get_filter_life(self) -> int | None:
        """Retrieve the filter life property of the dehumidifier.

        Returns:
          int: The filter life property value as an integer.

        """
        return await self.get_int_property("filter_life")

    async def get_filter_status(self) -> FilterStatus | None:
        """Retrieve the filter status property of the dehumidifier.

        Returns:
          int: The filter status property value as an integer.

        """
        filter_status = await self.get_int_property("filter_status")
        return FILTER_STATUS_BY_VALUE.get(filter_status)

    async def get_heat_exchanger_temp(self) -> int | None:
        """Retrieve the heat exchanger temperature property of the dehumidifier.

        Returns:
          int: The heat exchanger temperature property value as an integer.

        """
        return await self.get_int_property("heat_exchanger_temp")

    async def get_room_temp(self) -> int | None:
        """Retrieve the room temperature property of the dehumidifier.

        Returns:
          int: The room temperature property value as an integer.

        """
        return await self.get_int_property("room_temp")

    async def get_rotation_speed(self) -> int | None:
        """Retrieve the rotation speed property of the dehumidifier.

        Returns:
          int: The rotation speed property value as an integer.

        """
        return await self.get_int_property("rotation_speed")

    async def get_swing(self) -> OffOnStatus | None:
        """Retrieve the swing property of the dehumidifier.

        Returns:
          int: The swing property value as an integer.

        """
        swing = await self.get_int_property("swing")
        return OFF_ON_STATUS_BY_VALUE.get(swing)

    async def get_eco(self) -> OffOnStatus | None:
        """Retrieve the eco property of the dehumidifier.

        Returns:
          int: The eco property value as an integer.

        """
        eco = await self.get_int_property("set_eco")
        return OFF_ON_STATUS_BY_VALUE.get(eco)

    async def set_status(self, status: Status) -> object:
        """Set the operation status.

        - 1 On
        - 2 Off
        """
        device_dsn = urllib.parse.quote(await self.get_first_device(), safe="")
        return await self.post_request(
            f"apiv1/dsns/{device_dsn}/properties/set_status/datapoints.json",
            {"datapoint": {"value": status.value}},
        )

    async def set_humidity(self, value: int) -> object:
        """Set the target humidity level.

        - [0,100] %
        """
        device_dsn = urllib.parse.quote(await self.get_first_device(), safe="")
        return await self.post_request(
            f"apiv1/dsns/{device_dsn}/properties/humidity_setpoint/datapoints.json",
            {"datapoint": {"value": value}},
        )

    async def set_mode(self, mode: Mode) -> object:
        """Set the operation mode.

        - 1   Dehumidifier
        - 2   Dry Clothes
        - 3   Air purifier
        - 100 Real Feel
        """
        device_dsn = urllib.parse.quote(await self.get_first_device(), safe="")

        if mode == Mode.REAL_FEEL:
            return await self.post_request(
                f"apiv1/dsns/{device_dsn}/properties/activate_realfeel/datapoints.json",
                {"datapoint": {"value": REAL_FEEL_ACTIVATION_PAYLOAD}},
            )

        return await self.post_request(
            f"apiv1/dsns/{device_dsn}/properties/device_mode/datapoints.json",
            {"datapoint": {"value": mode.value}},
        )

    async def request_exit_real_feel(self) -> object:
        """Send the tested Real Feel exit request without following redirects."""
        device_dsn = urllib.parse.quote(await self.get_first_device(), safe="")
        return await self.post_request(
            f"apiv1/dsns/{device_dsn}/properties/activate_realfeel/datapoints.json",
            {"datapoint": {"value": REAL_FEEL_DEACTIVATION_PAYLOAD}},
            allow_redirects=False,
        )

    async def request_enter_real_feel(self) -> object:
        """Send one Real Feel activation request without following redirects."""
        device_dsn = urllib.parse.quote(await self.get_first_device(), safe="")
        return await self.post_request(
            f"apiv1/dsns/{device_dsn}/properties/activate_realfeel/datapoints.json",
            {"datapoint": {"value": REAL_FEEL_ACTIVATION_PAYLOAD}},
            allow_redirects=False,
        )

    async def set_swing(self, status: OffOnStatus) -> object:
        """Set the swing operation mode.

        - 0 Off
        - 1 On
        """
        device_dsn = urllib.parse.quote(await self.get_first_device(), safe="")
        return await self.post_request(
            f"apiv1/dsns/{device_dsn}/properties/swing/datapoints.json",
            {"datapoint": {"value": status.value}},
        )

    async def set_eco(self, status: OffOnStatus) -> object:
        """Set the eco operation mode.

        - 0 Off
        - 1 On
        """
        device_dsn = urllib.parse.quote(await self.get_first_device(), safe="")
        return await self.post_request(
            f"apiv1/dsns/{device_dsn}/properties/set_eco/datapoints.json",
            {"datapoint": {"value": status.value}},
        )

    async def set_rotation_speed(self, speed: int) -> object:
        """Set the fan rotation speed.

        - 1 Low
        - 2 Medium
        - 3 High
        """
        device_dsn = urllib.parse.quote(await self.get_first_device(), safe="")
        return await self.post_request(
            f"apiv1/dsns/{device_dsn}/properties/rotation_speed/datapoints.json",
            {"datapoint": {"value": speed}},
        )

    async def get_access_token(self) -> str:
        """Retrieve the access token.

        If the access token is already available as an attribute, it returns the existing token.
        Otherwise, it fetches a new access token.

        Returns:
          str: The access token.

        """
        self._ensure_valid_credentials()

        if (
            self.access_token is not None
            and self.access_token != ""
            and self.token_expiry > time.time()
        ):
            _LOGGER.debug("Using existing access token")
            return self.access_token

        return await self._request_access_token()

    def _discard_rejected_token(self, token: str) -> bool:
        """Make later requests renew a rejected token, unless renewal is paused."""
        if time.monotonic() < self._token_renewal_paused_until:
            return False
        if self.access_token == token:
            self.access_token = None
        return True

    def _pause_token_renewal(self) -> None:
        """Keep a rejected replacement instead of requesting more of them."""
        self._token_renewal_paused_until = time.monotonic() + TOKEN_RENEWAL_PAUSE

    async def _request_access_token(self) -> str:
        """Share a token request among concurrent callers."""
        if self._token_request is None:
            request = asyncio.create_task(self._fetch_access_token())
            self._token_request = request
            request.add_done_callback(self._token_request_finished)
        request = self._token_request
        self._token_waiters += 1
        try:
            # Unlike awaiting the task directly, wait does not propagate cancellation.
            await asyncio.wait((request,))
            return request.result()
        finally:
            self._token_waiters -= 1
            if self._token_waiters == 0 and not request.done():
                if self._token_request is request:
                    self._token_request = None
                request.cancel()

    async def _fetch_access_token(self) -> str:
        """Fetch a token and notify entities once if credentials are rejected."""
        try:
            return await self.get_new_access_token()
        except InvalidCredentialsError:
            self._invalid_credentials = True
            self._properties_idle.set()
            for listener in tuple(self._auth_listeners):
                listener()
            self._report_invalid_credentials()
            raise

    def _token_request_finished(self, request: asyncio.Task[str]) -> None:
        """Release a completed request and consume an otherwise unobserved error."""
        if self._token_request is request:
            self._token_request = None
        if not request.cancelled():
            request.exception()

    @property
    def closed(self) -> bool:
        """Whether the runtime client has been shut down."""
        return self._closed

    @property
    def invalid_credentials(self) -> bool:
        """Whether the provider confirmed rejection of this client's credentials."""
        return self._invalid_credentials

    def subscribe_auth_failure(
        self, listener: Callable[[], None]
    ) -> Callable[[], None]:
        """Subscribe to availability changes and return an unsubscribe callback."""
        if self._closed:
            return lambda: None
        self._auth_listeners.add(listener)
        return lambda: self._auth_listeners.discard(listener)

    def _ensure_valid_credentials(self) -> None:
        if self._closed:
            raise HomeAssistantError("DeLonghi client is closed")
        if self._invalid_credentials:
            raise InvalidCredentialsError("DeLonghi credentials were rejected")

    async def async_shutdown(self) -> None:
        """Cancel pending requests when the associated entry is unloaded."""
        if not self._closed:
            self._closed = True
            listeners = tuple(self._auth_listeners)
            self._auth_listeners.clear()
            for listener in listeners:
                try:
                    listener()
                except Exception as err:  # noqa: BLE001 - still notify others and close
                    _LOGGER.warning(
                        "Unable to update entity availability (%s)", type(err).__name__
                    )
        self.action_refresh.close()
        self._properties_idle.set()
        self.on_invalid_credentials = None
        requests = [
            request
            for request in (self._properties_request, self._token_request)
            if request is not None
        ]
        for request in requests:
            request.cancel()
        if requests:
            await asyncio.gather(*requests, return_exceptions=True)

    def _report_invalid_credentials(self) -> None:
        """Notify the runtime integration of a confirmed credential rejection."""
        if self.on_invalid_credentials is not None:
            self.on_invalid_credentials()

    async def get_new_access_token(self) -> str:
        """Retrieve a new access token using the refresh token if available.

        If no refresh token is available or the refresh token fails, it falls back to performing login and token acquisition.

        Returns:
          str: The new access token.

        """
        try:
            async with asyncio.timeout(SIGN_IN_DEADLINE):
                return await self._refresh_or_login()
        except (aiohttp.ClientError, TimeoutError) as err:
            # Transport exceptions can include the OAuth query string.
            _LOGGER.debug(
                "DeLonghi authentication transport error (%s)", type(err).__name__
            )
            raise TransientCloudError(
                "Unable to contact DeLonghi for authentication"
            ) from None
        except (LookupError, TypeError, ValueError, AttributeError) as err:
            # The provider's response can contain credentials or personal data.
            _LOGGER.debug(
                "DeLonghi authentication response parse error (%s)", type(err).__name__
            )
            raise HomeAssistantError(
                "Invalid DeLonghi authentication response"
            ) from None

    async def _refresh_or_login(self) -> str:
        """Refresh an existing token, using a full login when necessary."""
        if self.refresh_token is None or self.refresh_token == "":
            # If no refresh token is available, perform login and token acquisition
            return await self.get_new_refresh_token()

        _LOGGER.debug("Getting new access token")
        # Attempt to use the refresh token to get a new access token
        url = "https://user-field-eu.aylanetworks.com/users/refresh_token.json"
        headers = {
            "User-Agent": TOKEN_USER_AGENT,
            "Content-Type": "application/json",
        }
        body = {"user": {"refresh_token": self.refresh_token}}
        async with self.session.post(
            url, headers=headers, json=body, allow_redirects=False
        ) as response:
            _LOGGER.debug("Auth step refresh_token: HTTP %s", response.status)
            _raise_for_transient_response(response)
            if 300 <= response.status < 400:
                raise _auth_status_error(response.status)
            if response.status == 200:
                data = await response.json()
                return self._store_tokens(data)

            _LOGGER.warning(
                "Failed to refresh access token (HTTP %s); falling back to login",
                response.status,
            )

        return await self.get_new_refresh_token()

    async def get_new_refresh_token(self) -> str:
        """Obtain a new refresh token and access token.

        This method follows a multi-step process to authenticate with the Delonghi Dehumidifier API,
        retrieve user information, and obtain a new refresh token and access token.

        Steps:
        1. Start the authentication process by requesting an authorization code.
        2. Fetch Gigya session data.
        3. Perform login with user credentials.
        4. Retrieve user information.
        5. Provide user consent.
        6. Continue the authorization process to obtain an authorization code.
        7. Exchange the authorization code for an IDP access token.
        8. Exchange the IDP access token for an Ayla token.

        Returns:
          str: The new access token.

        """

        _LOGGER.debug("Getting new refresh token")

        # Step 1: Start authentication process
        url = f"https://fidm.eu1.gigya.com/oidc/op/v1.0/{API_KEY}/authorize"
        headers = {"User-Agent": BROWSER_USER_AGENT}
        params: dict[str, str | int] = {
            "client_id": CLIENT_ID,
            "response_type": "code",
            "redirect_uri": "https://google.it",
            "scope": "openid email profile UID comfort en alexa",
            "nonce": str(int(datetime.now().timestamp())),
        }
        context = await _oauth_parameter(
            self.session.get(
                url, headers=headers, params=params, allow_redirects=False
            ),
            "context",
            step="authorize",
        )

        # Step 2: Fetch Gigya session data
        url = "https://socialize.eu1.gigya.com/socialize.getIDs"
        headers = {"User-Agent": BROWSER_USER_AGENT}
        params = {
            "APIKey": API_KEY,
            "includeTicket": "true",
            "pageURL": "https://aylaopenid.delonghigroup.com/",
            "sdk": "js_latest",
            "sdkBuild": SDK_BUILD,
            "format": "json",
        }
        response = json.loads(
            await _auth_text(
                self.session.get(
                    url, headers=headers, params=params, allow_redirects=False
                ),
                step="session",
            )
        )

        ucid = response["ucid"]
        gmid = response["gmid"]
        gmid_ticket = response["gmidTicket"]

        # Step 3: Login
        url = "https://accounts.eu1.gigya.com/accounts.login"
        headers = {"User-Agent": BROWSER_USER_AGENT}
        data = {
            "loginID": self.email,
            "password": self.password,
            "sessionExpiration": 7884009,
            "targetEnv": "jssdk",
            "include": "profile,data,emails,subscriptions,preferences",
            "includeUserInfo": "true",
            "loginMode": "standard",
            "lang": self.language,
            "riskContext": await self.url_encode(_build_risk_context()),
            "APIKey": API_KEY,
            "source": "showScreenSet",
            "sdk": "js_latest",
            "authMode": "cookie",
            "pageURL": "https://aylaopenid.delonghigroup.com/",
            "gmid": gmid,
            "ucid": ucid,
            "sdkBuild": SDK_BUILD,
            "format": "json",
        }
        login_token = await _login_token(
            self.session.post(url, headers=headers, data=data, allow_redirects=False),
            step="login",
        )

        code = await self._complete_oidc_consent(
            context=context,
            login_token=login_token,
            gmid=gmid,
            ucid=ucid,
            gmid_ticket=gmid_ticket,
        )
        return await self._exchange_authorization_code(code)

    async def _complete_oidc_consent(
        self,
        *,
        context: str,
        login_token: str,
        gmid: str,
        ucid: str,
        gmid_ticket: str,
    ) -> str:
        """Fetch Gigya user info, submit consent, and return the OAuth code."""
        # Step 4: Get user info
        url = "https://socialize.eu1.gigya.com/socialize.getUserInfo"
        headers = {"User-Agent": BROWSER_USER_AGENT}
        data = {
            "enabledProviders": "*",
            "APIKey": API_KEY,
            "sdk": "js_latest",
            "login_token": login_token,
            "authMode": "cookie",
            "pageURL": "https://aylaopenid.delonghigroup.com/",
            "gmid": gmid,
            "ucid": ucid,
            "sdkBuild": SDK_BUILD,
            "format": "json",
        }
        response = json.loads(
            await _auth_text(
                self.session.post(
                    url, headers=headers, data=data, allow_redirects=False
                ),
                step="user_info",
            )
        )

        user_uid = response["UID"]
        user_uid_signature = response["UIDSignature"]
        user_signature_timestamp = response["signatureTimestamp"]

        # Step 5: Consent
        url = "https://aylaopenid.delonghigroup.com/OIDCConsentPage.php"
        headers = {"User-Agent": BROWSER_USER_AGENT}
        params: dict[str, str | int] = {
            "lang": self.language,
            "context": context,
            "clientID": CLIENT_ID,
            "scope": "openid+email+profile+UID+comfort+en+alexa",
            "UID": user_uid,
            "UIDSignature": user_uid_signature,
            "signatureTimestamp": user_signature_timestamp,
        }
        consent_page = await _auth_text(
            self.session.get(
                url, headers=headers, params=params, allow_redirects=False
            ),
            step="consent",
        )

        rest = consent_page.split("const consentObj2Sig = ")[1]
        signature = rest[1:].split(rest[0])[0]

        # Step 6: Authorization
        url = f"https://fidm.eu1.gigya.com/oidc/op/v1.0/{API_KEY}/authorize/continue"
        headers = {"User-Agent": BROWSER_USER_AGENT}
        params = {
            "context": context,
            "login_token": login_token,
            "consent": json.dumps(
                {
                    "scope": "openid email profile UID comfort en alexa",
                    "clientID": CLIENT_ID,
                    "context": context,
                    "UID": user_uid,
                    "consent": True,
                },
                separators=(",", ":"),
            ),
            "sig": signature,
            "gmidTicket": gmid_ticket,
        }
        return await _oauth_parameter(
            self.session.get(
                url, headers=headers, params=params, allow_redirects=False
            ),
            "code",
            step="continue",
        )

    async def _exchange_authorization_code(self, code: str) -> str:
        """Exchange the authorization code for IDP and Ayla access tokens."""
        # Step 7: Get IDP access token
        url = f"https://fidm.eu1.gigya.com/oidc/op/v1.0/{API_KEY}/token"
        headers = {
            "User-Agent": TOKEN_USER_AGENT,
            "Authorization": AUTHORIZATION_HEADER,
            "Content-Type": "application/x-www-form-urlencoded",
        }
        data = {
            "code": code,
            "grant_type": "authorization_code",
            "redirect_uri": "https://google.it",
        }
        response = json.loads(
            await _auth_text(
                self.session.post(
                    url, headers=headers, data=data, allow_redirects=False
                ),
                step="idp_token",
            )
        )

        idp_token = response["access_token"]

        # Step 8: Exchange IDP token for Ayla token
        url = "https://user-field-eu.aylanetworks.com/api/v1/token_sign_in"
        headers = {"User-Agent": TOKEN_USER_AGENT}
        data = {
            "app_id": APP_ID,
            "app_secret": APP_SECRET,
            "token": idp_token,
        }
        response = json.loads(
            await _auth_text(
                self.session.post(
                    url, headers=headers, data=data, allow_redirects=False
                ),
                step="ayla_token",
            )
        )

        return self._store_tokens(response)

    def _store_tokens(self, response: dict[str, str | int]) -> str:
        """Keep the previous tokens if the new response cannot be used."""
        access_token, refresh_token = (
            response["access_token"],
            response["refresh_token"],
        )
        if not isinstance(access_token, str) or not isinstance(refresh_token, str):
            _LOGGER.debug(
                "DeLonghi authentication response contained invalid token types"
            )
            raise HomeAssistantError("Invalid DeLonghi authentication response")
        if not access_token:
            return ""  # The caller treats an empty token as an unconfirmed login.
        expiry = time.time() + int(response["expires_in"])
        self.access_token = access_token
        self.refresh_token = refresh_token
        self.token_expiry = expiry
        return access_token

    @staticmethod
    async def _read_response(response: aiohttp.ClientResponse) -> object:
        """Decode a successful response or report its HTTP status."""
        _raise_for_transient_response(response)
        if response.status == HTTPStatus.FORBIDDEN:
            raise CloudPermissionDeniedError()
        if not 200 <= response.status < 300:
            raise CloudHTTPError(response.status)
        try:
            return await response.json()
        except (aiohttp.ContentTypeError, ValueError):
            # Successful responses can still contain HTML or undecodable provider data.
            raise HomeAssistantError("Invalid DeLonghi cloud response") from None

    async def get_request(self, path: str) -> object:
        """Send a GET request to the specified path.

        Args:
          path (str): The API endpoint path to send the GET request to.

        Returns:
          dict: The JSON response from the API.

        """
        started = time.monotonic()
        try:
            async with asyncio.timeout(READ_DEADLINE):
                try:
                    return await self._send_read(path, _FIRST_READ_TIMEOUT)
                except _TokenRejectedError as err:
                    if not self._discard_rejected_token(err.token):
                        raise
                    _LOGGER.debug("Repeating cloud read with a new access token")
                    return await self._repeat_rejected_read(path)
                except aiohttp.ClientConnectionError as err:
                    _LOGGER.debug(
                        "Repeating cloud read after %s (%.1fs)",
                        type(err).__name__,
                        time.monotonic() - started,
                    )
                try:
                    return await self._send_read(path, _LAST_READ_TIMEOUT)
                except _TokenRejectedError as err:
                    self._discard_rejected_token(err.token)
                    raise
        except (aiohttp.ClientError, TimeoutError) as err:
            _LOGGER.debug(
                "Cloud read failed with %s (%.1fs)",
                type(err).__name__,
                time.monotonic() - started,
            )
            raise

    async def _repeat_rejected_read(self, path: str) -> object:
        """Use the last attempt to find out whether a new token helps."""
        try:
            return await self._send_read(path, _LAST_READ_TIMEOUT)
        except _TokenRejectedError:
            self._pause_token_renewal()
            raise

    async def _send_read(self, path: str, timeout: aiohttp.ClientTimeout) -> object:
        """Send one GET request."""
        access_token = await self.get_access_token()
        async with self.session.get(
            f"https://ads-eu.aylanetworks.com/{path}",
            headers={
                "User-Agent": API_USER_AGENT,
                "Authorization": f"auth_token {access_token}",
            },
            allow_redirects=False,
            timeout=timeout,
        ) as response:
            if response.status == HTTPStatus.UNAUTHORIZED:
                raise _TokenRejectedError(access_token)
            return await self._read_response(response)

    async def post_request(
        self, path: str, body: dict[str, object], *, allow_redirects: bool | None = None
    ) -> object:
        """Send a POST request to the specified path with the given body.

        Args:
          path (str): The API endpoint path to send the request to.
          body (dict): The JSON-serializable body to include in the request.

        Returns:
          dict: The JSON response from the server.

        """

        url = f"https://ads-eu.aylanetworks.com/{path}"
        access_token = await self.get_access_token()
        headers = {
            "User-Agent": API_USER_AGENT,
            "Authorization": f"auth_token {access_token}",
            "Content-Type": "application/json",
        }
        if allow_redirects:
            raise ValueError("Device command redirects are not supported")
        guard = self.device_write_guard() if self.device_write_guard else nullcontext()
        async with guard, self.session.post(
            url,
            headers=headers,
            json=body,
            allow_redirects=False,
            timeout=_COMMAND_TIMEOUT,
        ) as response:
            if response.status == HTTPStatus.UNAUTHORIZED:
                self._discard_rejected_token(access_token)
            return await self._read_response(response)

    async def get_devices(self) -> list[str]:
        """Return validated associated device identities without selecting one."""
        devices = await self.get_request("apiv1/devices.json")
        if not isinstance(devices, list):
            raise InvalidDeviceListError("Invalid device list")
        if not devices:
            raise NoDevicesError("No associated devices")
        dsns = []
        for item in devices:
            if not isinstance(item, dict) or not isinstance(item.get("device"), dict):
                raise InvalidDeviceListError("Invalid device list")
            dsn = item["device"].get("dsn")
            if not usable_dsn(dsn) or dsn in dsns:
                raise InvalidDeviceListError("Invalid device list")
            dsns.append(dsn)
        return dsns

    async def verify_device(self, dsn: str) -> None:
        """Select the requested identity only after verifying account membership."""
        if self.device_dsn is not None and self.device_dsn != dsn:
            raise DeviceNotAvailableError("Selected device cannot be changed")
        if dsn not in await self.get_devices():
            raise DeviceNotAvailableError("Selected device is not available")
        self.device_dsn = dsn

    async def get_first_device(self) -> str:
        """Return the verified selection; never discover by list position."""
        if self.device_dsn is None:
            raise DeviceNotSelectedError("No device selected")
        return self.device_dsn

    async def get_property(self, name: str) -> object:
        """Retrieve the value of a specific property from the device.

        Args:
          name (str): The name of the property to retrieve.

        Returns:
          The value of the specified property, or None if the property is not found.

        """
        device_properties = await self.get_properties()
        return next(
            (
                prop.get("value")
                for prop in device_properties
                if isinstance(prop, dict) and prop.get("name") == name
            ),
            None,
        )

    async def get_str_property(self, name: str) -> str:
        """Retrieve the str value of a specific property from the device.

        Args:
          name (str): The name of the property to retrieve.

        Returns:
          The value of the specified property.

        """
        return str(await self.get_property(name))

    async def get_int_property(self, name: str) -> int | None:
        """Retrieve the int value of a specific property from the device.

        Args:
          name (str): The name of the property to retrieve.

        Returns:
          The value of the specified property.

        """
        return parse_integer_state(await self.get_property(name))

    async def get_properties(self) -> list[object]:
        """Retrieve the properties of the device.

        This method fetches the device properties from the API if they have not been
        retrieved in the last 10 seconds. If the properties were retrieved recently,
        it returns the cached properties.

        Returns:
          list: A list of device properties.

        """
        await self._wait_for_current_properties()
        now = time.time()
        if (
            self.device_properties is not None
            and self.device_properties_timestamp is not None
            and now - self.device_properties_timestamp < 10
        ):
            return self.device_properties

        return await self._request_properties()

    async def _wait_for_current_properties(self) -> None:
        """Let an older GET drain before allowing post-command readers."""
        self._ensure_valid_credentials()
        while (
            self._properties_request is not None
            and self._properties_request_generation < self._properties_generation
        ):
            await self._properties_idle.wait()
            self._ensure_valid_credentials()

    async def _request_properties(self) -> list[object]:
        """Join a shared GET, releasing it after its last reader leaves."""
        if self._properties_request is None:
            self._properties_request_generation = self._properties_generation
            self._properties_idle.clear()
            request = asyncio.create_task(
                self._fetch_properties(self._properties_generation)
            )
            self._properties_request = request
            request.add_done_callback(self._properties_request_finished)
        request = self._properties_request
        self._properties_waiters += 1
        try:
            await asyncio.wait((request,))
            properties = request.result()
            self._ensure_valid_credentials()
            return properties
        finally:
            self._properties_waiters -= 1
            if self._properties_waiters == 0:
                if self._properties_request is request:
                    self._properties_request = None
                    self._properties_idle.set()
                if not request.done():
                    request.cancel()

    def invalidate_properties(self) -> None:
        """Require future readers to fetch a post-command snapshot."""
        self._properties_generation += 1
        self.device_properties_timestamp = 0

    def _current_properties_request(self, generation: int) -> bool:
        """Only a live request for this generation can publish data or availability."""
        return (
            self._properties_request is asyncio.current_task()
            and generation == self._properties_generation
            and not self.closed
            and not self.invalid_credentials
        )

    def _set_properties_available(self, available: bool) -> None:
        """Announce each connectivity transition once, after successful setup polling."""
        if self.device_properties is None or self._properties_available == available:
            return
        self._properties_available = available
        if available:
            _LOGGER.info("DeLonghi cloud device data is available again")
        else:
            _LOGGER.info("DeLonghi cloud device data is unavailable")

    async def _fetch_properties(self, generation: int) -> list[object]:
        """Fetch a snapshot once for all current readers."""
        device_dsn = urllib.parse.quote(await self.get_first_device(), safe="")
        request_started = time.monotonic()
        try:
            device_properties = await self.get_request(
                f"apiv1/dsns/{device_dsn}/properties.json"
            )
            self._ensure_valid_credentials()
            if not isinstance(device_properties, list):
                raise HomeAssistantError("Invalid DeLonghi property list")
            properties = [
                item.get("property") for item in property_records(device_properties)
            ]
        except InvalidCredentialsError:
            raise InvalidCredentialsError(
                "DeLonghi credentials were rejected"
            ) from None
        except Exception as err:  # noqa: BLE001 - sanitize shared task errors
            if self._current_properties_request(generation):
                self._set_properties_available(False)
            raise _safe_property_error(err) from None
        # An abandoned, cancellation-resistant request must not replace newer data.
        if self._current_properties_request(generation):
            self._set_properties_available(True)
            self.device_properties = properties
            self.device_properties_request_started = request_started
            self.device_properties_timestamp = time.time()
            self._status_report.record(properties)
        return properties

    def _properties_request_finished(self, request: asyncio.Task[list[object]]) -> None:
        """Release a finished request and consume any unobserved error."""
        if self._properties_request is request and not self._properties_waiters:
            self._properties_request = None
            self._properties_idle.set()
        if not request.cancelled():
            request.exception()

    async def url_encode(self, value: str) -> str:
        """URL-encodes a given string.

        Args:
          value (str): The string to be URL-encoded.

        Returns:
          str: The URL-encoded string.

        """
        return urllib.parse.quote(value)
