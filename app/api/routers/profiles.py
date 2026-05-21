from uuid import UUID
from pathlib import Path
from typing import Annotated
from redis.asyncio import Redis
from datetime import datetime, timezone
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import APIRouter, Depends, Query, Request, Header, UploadFile, File


from app.api.models.users import User
from app.api.services.profile_service import profile_service_v1
from app.core.exceptions import VersionError, InvalidFormatError
from app.dependencies import get_session, get_client, required_roles, get_redis_db
from app.api.schemas.profiles import (
    ProfileV1,
    ProfileStatV1,
    StatResponseV1,
    UploadReasonV1,
    ProfileExistV1,
    ProfileCreateV1,
    UploadResponseV1,
    ProfileResponseV1,
    PaginatedResponseV1,
)


profile_router_v1 = APIRouter()


@profile_router_v1.get(
    "/profiles",
    status_code=200,
    response_model=PaginatedResponseV1,
    description="Get all profile",
)
async def get_all_profiles(
    request: Request,
    x_api_version: Annotated[str, Header()],
    _: Annotated[User, Depends(required_roles(["analyst", "admin"]))],
    session: Annotated[AsyncSession, Depends(get_session)],
    redis_db: Annotated[Redis, Depends(get_redis_db)],
    gender: Annotated[
        str, Query(description="Filter profiles by gender (male, female)")
    ] = None,
    age_group: Annotated[
        str,
        Query(
            description="Filter profiles by age_group (child, teenager, adult, senior)"
        ),
    ] = None,
    country_id: Annotated[
        str, Query(description="Filter profiles by country code (2-letter ISO)")
    ] = None,
    min_age: Annotated[
        str, Query(description="Set a minimum age to view profiles from")
    ] = None,
    max_age: Annotated[
        str, Query(description="Set a maximum age to view profiles to")
    ] = None,
    min_gender_probability: Annotated[
        str, Query(description="Set a minimum age probability to view profiles from")
    ] = None,
    min_country_probability: Annotated[
        str,
        Query(description="Set a minimum country probability to view profiles from"),
    ] = None,
    sort_by: Annotated[
        str, Query(description="Sort by any of (age, created_at, gender_probability)")
    ] = None,
    order: Annotated[str, Query(description="Order in asc or desc")] = None,
    page: Annotated[str, Query(description="Select what page to view")] = "1",
    limit: Annotated[
        str, Query(description="Set the total profiles to return per page")
    ] = "10",
):
    if not x_api_version:
        raise VersionError()

    data: dict = await profile_service_v1.get_profiles(
        request,
        redis_db,
        session,
        gender,
        age_group,
        country_id,
        min_age,
        max_age,
        min_gender_probability,
        min_country_probability,
        sort_by,
        order,
        page,
        limit,
    )

    links: dict = data.get("links")
    profiles: list[ProfileV1] = data.get("profiles")
    return PaginatedResponseV1(
        data=profiles, page=int(page), limit=int(limit), links=links
    )


@profile_router_v1.get(
    "/profiles/search",
    status_code=200,
    response_model=PaginatedResponseV1,
    description="Search for a profile using the allowed query words",
)
async def search_for_profiles(
    request: Request,
    x_api_version: Annotated[str, Header()],
    _: Annotated[User, Depends(required_roles(["analyst", "admin"]))],
    redis_db: Annotated[Redis, Depends(get_redis_db)],
    session: Annotated[AsyncSession, Depends(get_session)],
    q: Annotated[str, Query(description="Query field to search for profiles")],
    page: Annotated[str, Query(description="Select what page to view")] = "1",
    limit: Annotated[
        str, Query(description="Set the total profiles to return per page")
    ] = "10",
):
    if not x_api_version:
        raise VersionError()

    data: dict = await profile_service_v1.search_for_profiles(
        q,
        page,
        limit,
        session,
        redis_db
    )

    links: dict = data.get("links")
    profiles: list[ProfileV1] = data.get("profiles")
    return PaginatedResponseV1(
        data=profiles, page=int(page), limit=int(limit), links=links
    )


@profile_router_v1.get(
    "/profiles/export",
    status_code=200,
    response_class=FileResponse,
    description="Get profiles as a csv file",
)
async def export_csv(
    request: Request,
    x_api_version: Annotated[str, Header()],
    format: Annotated[
        str, Query(description="Export format. Only csv format is supported")
    ],
    _: Annotated[User, Depends(required_roles(["analyst", "admin"]))],
    redis_db: Annotated[Redis, Depends(get_redis_db)],
    session: Annotated[AsyncSession, Depends(get_session)],
    gender: Annotated[
        str, Query(description="Filter profiles by gender (male, female)")
    ] = None,
    age_group: Annotated[
        str,
        Query(
            description="Filter profiles by age_group (child, teenager, adult, senior)"
        ),
    ] = None,
    country_id: Annotated[
        str, Query(description="Filter profiles by country code (2-letter ISO)")
    ] = None,
    min_age: Annotated[
        str, Query(description="Set a minimum age to view profiles from")
    ] = None,
    max_age: Annotated[
        str, Query(description="Set a maximum age to view profiles to")
    ] = None,
    min_gender_probability: Annotated[
        str, Query(description="Set a minimum age probability to view profiles from")
    ] = None,
    min_country_probability: Annotated[
        str,
        Query(description="Set a minimum country probability to view profiles from"),
    ] = None,
    sort_by: Annotated[
        str, Query(description="Sort by any of (age, created_at, gender_probability)")
    ] = None,
    order: Annotated[str, Query(description="Order in asc or desc")] = None,
    page: Annotated[str, Query(description="Select what page to view")] = "1",
    limit: Annotated[
        str, Query(description="Set the total profiles to return per page")
    ] = "10",
):
    if format.lower() != "csv":
        raise InvalidFormatError(format)

    if not x_api_version:
        raise VersionError()

    export_path: Path = await profile_service_v1.export_csv(
        request,
        redis_db,
        session,
        gender,
        age_group,
        country_id,
        min_age,
        max_age,
        min_gender_probability,
        min_country_probability,
        sort_by,
        order,
        page,
        limit,
    )

    filename: str = f"profiles_{datetime.now(timezone.utc).isoformat()}"
    return FileResponse(
        path=export_path,
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


@profile_router_v1.get(
    "/profiles/stats",
    status_code=200,
    response_model=StatResponseV1,
    description="Get a profile stats",
)
async def get_stats(
    request: Request,
    x_api_version: Annotated[str, Header()],
    _: Annotated[User, Depends(required_roles(["analyst", "admin"]))],
    session: Annotated[AsyncSession, Depends(get_session)],
):
    if not x_api_version:
        raise VersionError()

    stats: ProfileStatV1 = await profile_service_v1.get_stats(session)
    return StatResponseV1(data=stats)


@profile_router_v1.get(
    "/profiles/{profile_id}",
    status_code=200,
    response_model=ProfileResponseV1,
    description="Get a profile",
)
async def get_profile_by_id(
    request: Request,
    profile_id: UUID,
    x_api_version: Annotated[str, Header()],
    _: Annotated[User, Depends(required_roles(["analyst", "admin"]))],
    session: Annotated[AsyncSession, Depends(get_session)],
):
    if not x_api_version:
        raise VersionError()

    profile: ProfileV1 = await profile_service_v1.get_profile(profile_id, session)
    return ProfileResponseV1(data=profile)


@profile_router_v1.post(
    "/profiles",
    status_code=201,
    response_model=ProfileExistV1 | ProfileResponseV1,
    description="Create a profile",
)
async def create_profile(
    request: Request,
    x_api_version: Annotated[str, Header()],
    profile_create: ProfileCreateV1,
    _: Annotated[User, Depends(required_roles(["admin"]))],
    client: Annotated[tuple, Depends(get_client)],
    session: Annotated[AsyncSession, Depends(get_session)],
):
    if not x_api_version:
        raise VersionError()

    profile_data: dict = await profile_service_v1.create_profile(
        profile_create, client, session
    )
    exists: bool = profile_data.get("exists")
    user_profile: ProfileV1 = profile_data.get("data")

    return (
        ProfileExistV1(data=user_profile)
        if exists
        else ProfileResponseV1(data=user_profile)
    )


@profile_router_v1.post(
    "/profiles/upload",
    status_code=201,
    response_model=UploadResponseV1,
    description="Upload csv file containing profile data"
)
async def upload_csv(
    request: Request,
    csv_file: Annotated[UploadFile, File(..., description="Upload csv file")],
    x_api_version: Annotated[str, Header()],
    _: Annotated[User, Depends(required_roles(["analyst", "admin"]))],
):
    if not x_api_version:
        raise VersionError()

    env: str | None = request.headers.get("env")

    data, reason = await profile_service_v1.upload_profiles(csv_file, env)

    upload_reason: UploadReasonV1 = UploadReasonV1(**reason)
    return UploadResponseV1(**data, reasons=upload_reason)


@profile_router_v1.delete(
    "/profiles/{profile_id}", status_code=204, description="Delete a profile"
)
async def delete_profile(
    request: Request,
    profile_id: UUID,
    x_api_version: Annotated[str, Header()],
    _: Annotated[User, Depends(required_roles(["admin"]))],
    session: Annotated[AsyncSession, Depends(get_session)],
):
    if not x_api_version:
        raise VersionError()

    await profile_service_v1.delete_profile(profile_id, session)
