"""
pytest-bdd tests for resource model functionality.

Run with:
    python3 -m pytest tests/test_resource_model_bdd.py -q
"""

from datetime import date, datetime
import json
import logging
import tempfile
from pathlib import Path
from pytest_bdd import given, parsers, scenarios, then, when
import pytest

from gantt_app.core.resource_model import (
    DAYS, AccrueAt, CostResource, DaysOffRange, MaterialResource, Resource,
    ResourceRepository, ResourceType, SchedulePattern, TeamPool,
    capacity_from_entry, default_daily_capacity,
    material_assignment_cost, material_quantity, parse_material_units,
)


# Load the Gherkin scenarios
scenarios("features/resource_model.feature")


# SCENARIO: Resource round trip preserves enum and mappings
@given("a named resource with team memberships and project assignments", target_fixture="named_resource")
def named_resource():
    return Resource(
        id="res_1",
        resource_type=ResourceType.NAMED,
        name="John Doe",
        role_type="QA Manager",
        weekly_capacity_hours=40,
        cost_per_hour=75,
        team_memberships={"team_1": 0.6},
        assigned_project_ids=["Project A", "Project B"],
    )


@when("serialized to dict and deserialized back as resource", target_fixture="restored_resource")
def serialize_deserialize_resource(named_resource):
    return Resource.from_dict(named_resource.to_dict())


@then("the restored resource should equal the original")
def check_restored_equals_original(restored_resource, named_resource):
    assert restored_resource == named_resource


@then("the resource type should be preserved as NAMED")
def check_resource_type_preserved(restored_resource):
    assert restored_resource.resource_type is ResourceType.NAMED


# SCENARIO: Days off ranges round trip with a resource
@given("a resource with days off range for summer vacation", target_fixture="resource_with_days_off")
def resource_with_days_off():
    return Resource(
        id="res_1",
        resource_type=ResourceType.NAMED,
        name="John Doe",
        role_type="QA Manager",
        weekly_capacity_hours=40,
        cost_per_hour=75,
        days_off=[DaysOffRange(date(2026, 8, 10), date(2026, 8, 20), "Summer Vacation")],
    )


@when("serialized to dict and deserialized back with days off", target_fixture="restored_resource_days_off")
def serialize_deserialize_resource_days_off(resource_with_days_off):
    return Resource.from_dict(resource_with_days_off.to_dict())


@then("the days off should be preserved")
def check_days_off_preserved(restored_resource_days_off, resource_with_days_off):
    assert restored_resource_days_off.days_off == resource_with_days_off.days_off


@then("the days off reason should be preserved")
def check_days_off_reason_preserved(restored_resource_days_off):
    assert restored_resource_days_off.days_off[0].reason == "Summer Vacation"


# SCENARIO: Days off range rejects end before start
@when("creating a days off range with end before start")
def create_invalid_days_off_range():
    with pytest.raises(ValueError):
        DaysOffRange(date(2026, 8, 20), date(2026, 8, 10), "Invalid")


@then("a ValueError should be raised for invalid date range")
def check_value_error_raised_for_invalid_date_range():
    # The ValueError is already raised in the When step
    pass


# SCENARIO: Resource rejects team type and invalid numbers
@when("creating a resource with TEAM type")
def create_team_type_resource():
    with pytest.raises(ValueError):
        Resource(
            id="res_1",
            resource_type=ResourceType.TEAM,
            name="Test",
            role_type="Test",
            weekly_capacity_hours=40,
            cost_per_hour=75,
        )


@then("a ValueError should be raised for TEAM type resource")
def check_value_error_raised_for_team_type():
    # The ValueError is already raised in the When step
    pass


@when("creating a resource with negative weekly capacity")
def create_negative_capacity_resource():
    with pytest.raises(ValueError):
        Resource(
            id="res_1",
            resource_type=ResourceType.NAMED,
            name="Test",
            role_type="Test",
            weekly_capacity_hours=-1,
            cost_per_hour=75,
        )


@then("a ValueError should be raised for negative weekly capacity")
def check_value_error_raised_for_negative_capacity():
    # The ValueError is already raised in the When step
    pass


@when("creating a resource with negative team membership percentage")
def create_negative_membership_resource():
    with pytest.raises(ValueError):
        Resource(
            id="res_1",
            resource_type=ResourceType.NAMED,
            name="Test",
            role_type="Test",
            weekly_capacity_hours=40,
            cost_per_hour=75,
            team_memberships={"team_1": -0.01},
        )


@then("a ValueError should be raised for negative team membership")
def check_value_error_raised_for_negative_membership():
    # The ValueError is already raised in the When step
    pass


# SCENARIO: Dynamic team capacity uses member percentages
@given("a team and resources with various membership percentages", target_fixture="team_with_members")
def team_with_members():
    team = TeamPool(id="team_1", name="Core QA")
    full_time = Resource(
        id="res_1",
        resource_type=ResourceType.NAMED,
        name="John Doe",
        role_type="QA Manager",
        weekly_capacity_hours=40,
        cost_per_hour=75,
        team_memberships={"team_1": 0.6},
    )
    placeholder = Resource(
        id="res_2",
        resource_type=ResourceType.GENERIC,
        name="QA Engineer #1",
        role_type="QA",
        weekly_capacity_hours=30,
        cost_per_hour=60,
        team_memberships={"team_1": 0.5},
    )
    
    return {
        'team': team,
        'full_time': full_time,
        'placeholder': placeholder,
        'members': [full_time, placeholder]
    }


@then("the calculated effective capacity should be correct")
def check_dynamic_team_capacity(team_with_members):
    team = team_with_members['team']
    members = team_with_members['members']
    assert team.calculate_effective_capacity(members) == 39


# SCENARIO: Fixed team capacity overrides members
@given("a team with fixed capacity", target_fixture="fixed_team")
def fixed_team():
    return TeamPool(
        id="team_1",
        name="Core QA",
        is_fixed_capacity=True,
        fixed_hours=160
    )


@then("the calculated effective capacity should be the fixed hours")
def check_fixed_team_capacity(fixed_team):
    assert fixed_team.calculate_effective_capacity([]) == 160


# SCENARIO: Team allocation accepts percentages and zero detaches
@given("a resource repository with resources and teams for 60 percent allocation", target_fixture="repository_with_resources_teams_60_percent")
def repository_with_resources_teams_60_percent():
    repository = ResourceRepository()
    resource = Resource(
        id="res_1",
        resource_type=ResourceType.NAMED,
        name="John Doe",
        role_type="QA Manager",
        weekly_capacity_hours=40,
        cost_per_hour=75,
    )
    team = TeamPool(id="team_1", name="Core QA")
    
    repository.add_resource(resource)
    repository.add_team(team)
    
    return repository


@when("setting team allocation to 60 percent", target_fixture="repo_60_percent")
def set_60_percent_allocation(repository_with_resources_teams_60_percent):
    repo = repository_with_resources_teams_60_percent
    repo.set_team_allocation("res_1", "team_1", 60)
    return repo


@then("the resource team memberships should be updated for 60 percent")
def check_60_percent_allocation(repo_60_percent):
    assert repo_60_percent.resources["res_1"].team_memberships == {"team_1": 0.6}


@given("a resource repository with resources and teams having 200 percent allocation", target_fixture="repo_with_200_percent")
def repo_with_200_percent_allocation():
    repository = ResourceRepository()
    resource = Resource(
        id="res_1",
        resource_type=ResourceType.NAMED,
        name="John Doe",
        role_type="QA Manager",
        weekly_capacity_hours=40,
        cost_per_hour=75,
    )
    team = TeamPool(id="team_1", name="Core QA")
    
    repository.add_resource(resource)
    repository.add_team(team)
    repository.set_team_allocation("res_1", "team_1", 200)
    
    return repository


@when("setting team allocation to 200 percent", target_fixture="repo_200_percent_updated")
def set_200_percent_allocation(repo_with_200_percent):
    repo = repo_with_200_percent
    # Already set to 200, just return the repo
    return repo


@then("the resource team memberships should be updated for 200 percent")
def check_200_percent_allocation(repo_200_percent_updated):
    assert repo_200_percent_updated.resources["res_1"].team_memberships == {"team_1": 2.0}


@then("the team effective capacity should be calculated correctly for 200 percent")
def check_team_capacity_200_percent(repo_200_percent_updated):
    assert repo_200_percent_updated.teams["team_1"].calculate_effective_capacity(
        list(repo_200_percent_updated.resources.values())
    ) == 80


@given("a resource repository with resources and teams having high allocation", target_fixture="repo_with_high_allocation")
def repo_with_high_allocation():
    repository = ResourceRepository()
    resource = Resource(
        id="res_1",
        resource_type=ResourceType.NAMED,
        name="John Doe",
        role_type="QA Manager",
        weekly_capacity_hours=40,
        cost_per_hour=75,
    )
    team = TeamPool(id="team_1", name="Core QA")
    
    repository.add_resource(resource)
    repository.add_team(team)
    repository.set_team_allocation("res_1", "team_1", 200)  # Set to 200 first
    
    return repository


@when("setting team allocation to zero percent", target_fixture="repo_zero_percent")
def set_zero_percent_allocation(repo_with_high_allocation):
    repo = repo_with_high_allocation
    repo.set_team_allocation("res_1", "team_1", 0)
    return repo


@then("the resource should be detached from the team")
def check_zero_percent_allocation(repo_zero_percent):
    assert repo_zero_percent.resources["res_1"].team_memberships == {}


@given("a resource repository with resources and teams for negative allocation test", target_fixture="repository_with_resources_teams_negative")
def repository_with_resources_teams_negative():
    repository = ResourceRepository()
    resource = Resource(
        id="res_1",
        resource_type=ResourceType.NAMED,
        name="John Doe",
        role_type="QA Manager",
        weekly_capacity_hours=40,
        cost_per_hour=75,
    )
    team = TeamPool(id="team_1", name="Core QA")
    
    repository.add_resource(resource)
    repository.add_team(team)
    repository.set_team_allocation("res_1", "team_1", 60)  # Set to 60 first
    
    return repository


@when("setting team allocation to negative value")
def set_negative_allocation(repository_with_resources_teams_negative):
    repo = repository_with_resources_teams_negative
    with pytest.raises(ValueError):
        repo.set_team_allocation("res_1", "team_1", -1)


@then("a ValueError should be raised for negative allocation")
def check_value_error_raised_for_negative_allocation():
    # The ValueError is already raised in the When step
    pass


# SCENARIO: Over capacity allocation survives serialization
@given("a resource with over capacity team membership", target_fixture="over_capacity_resource")
def over_capacity_resource():
    return Resource(
        id="res_1",
        resource_type=ResourceType.NAMED,
        name="John Doe",
        role_type="QA Manager",
        weekly_capacity_hours=40,
        cost_per_hour=75,
        team_memberships={"team_1": 2.0},
    )


@when("serialized to dict and deserialized back with over capacity", target_fixture="restored_over_capacity_resource")
def serialize_deserialize_over_capacity(over_capacity_resource):
    return Resource.from_dict(over_capacity_resource.to_dict())


@then("the over capacity allocation should be preserved")
def check_over_capacity_preserved(restored_over_capacity_resource):
    assert restored_over_capacity_resource.team_memberships == {"team_1": 2.0}


# SCENARIO: Removing team cleans every resource membership
@given("a resource repository with teams and resources", target_fixture="repository_with_teams_resources")
def repository_with_teams_resources():
    repository = ResourceRepository()
    team = TeamPool(id="team_1", name="Core QA")
    resource = Resource(
        id="res_1",
        resource_type=ResourceType.NAMED,
        name="John Doe",
        role_type="QA Manager",
        weekly_capacity_hours=40,
        cost_per_hour=75,
        team_memberships={"team_1": 0.6},
    )
    
    repository.add_team(team)
    repository.add_resource(resource)
    
    return repository


@when("a team is removed", target_fixture="repo_after_team_removal")
def remove_team_from_repository(repository_with_teams_resources):
    repo = repository_with_teams_resources
    repo.remove_team("team_1")
    return repo


@then("the team should not be in the repository")
def check_team_removed(repo_after_team_removal):
    assert "team_1" not in repo_after_team_removal.teams


@then("the resource team memberships should be cleaned")
def check_resource_memberships_cleaned(repo_after_team_removal):
    assert repo_after_team_removal.resources["res_1"].team_memberships == {}


# SCENARIO: Generic swap preserves identity and allocations
@given("a resource repository with generic and named resources", target_fixture="repository_with_generic_named")
def repository_with_generic_named():
    repository = ResourceRepository()
    generic = Resource(
        id="placeholder",
        resource_type=ResourceType.GENERIC,
        name="DevOps Engineer #1",
        role_type="DevOps",
        weekly_capacity_hours=40,
        cost_per_hour=75,
        assigned_project_ids=["Project A"],
        team_memberships={"team_1": 0.4},
    )
    named = Resource(
        id="person",
        resource_type=ResourceType.NAMED,
        name="Jane Smith",
        role_type="Senior DevOps",
        weekly_capacity_hours=32,
        cost_per_hour=90,
        assigned_project_ids=["Project B"],
    )
    
    repository.add_resource(generic)
    repository.add_resource(named)
    
    return repository


@when("swapping a generic resource with a named resource", target_fixture="swap_result")
def swap_generic_with_named(repository_with_generic_named):
    repo = repository_with_generic_named
    return repo.swap_generic("placeholder", "person")


@then("the replacement should preserve the original ID")
def check_swap_preserves_id(swap_result):
    assert swap_result.id == "placeholder"


@then("the replacement should have the named resource properties")
def check_swap_preserves_named_properties(swap_result):
    assert swap_result.name == "Jane Smith"
    assert swap_result.resource_type is ResourceType.NAMED


@then("the replacement should preserve team memberships")
def check_swap_preserves_team_memberships(swap_result):
    assert swap_result.team_memberships == {"team_1": 0.4}


@then("the replacement should preserve assigned project IDs")
def check_swap_preserves_project_ids(swap_result):
    assert swap_result.assigned_project_ids == ["Project A", "Project B"]


@then("the named resource should be added to repository")
def check_swap_adds_named_resource(repository_with_generic_named, swap_result):
    repo = repository_with_generic_named
    assert "person" in repo.resources


# SCENARIO: Standard full week weekend and continuous defaults
@then("standard schedule should have 8 hours on weekdays and 0 on weekends")
def check_standard_schedule_defaults():
    expected = [8, 8, 8, 8, 8, 0, 0]
    actual = list(default_daily_capacity(SchedulePattern.STANDARD).values())
    assert actual == expected


@then("full week schedule should sum to 40 hours")
def check_full_week_schedule_defaults():
    total = sum(default_daily_capacity(SchedulePattern.FULL_WEEK).values())
    assert abs(total - 40) < 0.001  # Use almost equal for float comparison


@then("weekend only schedule should have 0 on weekdays and 8 on weekends")
def check_weekend_only_schedule_defaults():
    expected = [0, 0, 0, 0, 0, 8, 8]
    actual = list(default_daily_capacity(SchedulePattern.WEEKEND_ONLY).values())
    assert actual == expected


@then("continuous schedule should have 24 hours every day")
def check_continuous_schedule_defaults():
    expected = [24] * 7
    actual = list(default_daily_capacity(SchedulePattern.CONTINUOUS).values())
    assert actual == expected


# SCENARIO: Capacity units recalculate daily weekly and fte
@given("capacity entries with different units", target_fixture="capacity_entries")
def capacity_entries():
    weekly = capacity_from_entry(SchedulePattern.STANDARD, 20, "Weekly Hours")
    daily = capacity_from_entry(SchedulePattern.WEEKEND_ONLY, 12, "Daily Hours")
    fte = capacity_from_entry(SchedulePattern.FULL_WEEK, 1.5, "FTE")
    
    return {'weekly': weekly, 'daily': daily, 'fte': fte}


@then("weekly hours capacity should be calculated correctly")
def check_weekly_capacity(capacity_entries):
    expected = [4, 4, 4, 4, 4, 0, 0]
    actual = list(capacity_entries['weekly'].values())
    assert actual == expected


@then("daily hours capacity should be calculated correctly")
def check_daily_capacity(capacity_entries):
    expected = [0, 0, 0, 0, 0, 12, 12]
    actual = list(capacity_entries['daily'].values())
    assert actual == expected


@then("FTE capacity should be calculated correctly")
def check_fte_capacity(capacity_entries):
    total = sum(capacity_entries['fte'].values())
    assert abs(total - 60) < 0.001  # 1.5 FTE * 40 hours = 60 hours


# SCENARIO: Custom daily grid drives weekly capacity and fte
@given("a resource with custom daily capacity", target_fixture="resource_with_custom_capacity")
def resource_with_custom_capacity():
    resource = Resource(
        id="res_1",
        resource_type=ResourceType.NAMED,
        name="John Doe",
        role_type="QA Manager",
        weekly_capacity_hours=40,
        cost_per_hour=75,
    )
    resource.set_daily_capacity(dict(zip(DAYS, [8, 4, 8, 4, 0, 0, 0])))
    return resource


@then("the schedule pattern should be CUSTOM")
def check_custom_schedule_pattern(resource_with_custom_capacity):
    assert resource_with_custom_capacity.schedule_pattern is SchedulePattern.CUSTOM


@then("the weekly capacity hours should be calculated correctly")
def check_custom_weekly_capacity(resource_with_custom_capacity):
    assert resource_with_custom_capacity.weekly_capacity_hours == 24


@then("the FTE should be calculated correctly")
def check_custom_fte(resource_with_custom_capacity):
    assert resource_with_custom_capacity.fte == 0.6


# SCENARIO: Daily workload flags only the overbooked day
@given("a resource with workload status", target_fixture="resource_with_workload")
def resource_with_workload():
    return Resource(
        id="res_1",
        resource_type=ResourceType.NAMED,
        name="John Doe",
        role_type="QA Manager",
        weekly_capacity_hours=40,
        cost_per_hour=75,
    )


@then("overbooked days should be flagged correctly")
def check_overbooked_flag(resource_with_workload):
    workload_status_result = resource_with_workload.workload_status({"mon": 10, "tue": 0})
    assert workload_status_result["mon"]["overallocated"] is True
    assert workload_status_result["tue"]["overallocated"] is False


@then("percentages should be calculated correctly")
def check_workload_percentages(resource_with_workload):
    workload_status_result = resource_with_workload.workload_status({"mon": 10, "tue": 0})
    assert workload_status_result["mon"]["percentage"] == 125


# SCENARIO: Workload by calendar date uses that weekdays capacity
@given("a resource with workload for specific dates", target_fixture="resource_with_date_workload")
def resource_with_date_workload():
    return Resource(
        id="res_1",
        resource_type=ResourceType.NAMED,
        name="John Doe",
        role_type="QA Manager",
        weekly_capacity_hours=40,
        cost_per_hour=75,
    )


@then("workload status should use the correct weekday capacity")
def check_date_workload_capacity(resource_with_date_workload):
    date_workload_status_result = resource_with_date_workload.workload_status_for_dates({
        date(2026, 8, 31): 10,
        "2026-09-05": 2,
    })
    assert date_workload_status_result["2026-08-31"]["percentage"] == 125
    assert date_workload_status_result["2026-08-31"]["overallocated"] is True


@then("overallocated status should be set correctly")
def check_date_overallocated_status(resource_with_date_workload):
    date_workload_status_result = resource_with_date_workload.workload_status_for_dates({
        date(2026, 8, 31): 10,
        "2026-09-05": 2,
    })
    assert date_workload_status_result["2026-09-05"]["capacity"] == 0
    assert date_workload_status_result["2026-09-05"]["overallocated"] is True


# SCENARIO: Team daily capacity applies each member split
@given("a team with resources having different schedules and memberships", target_fixture="team_with_schedule_members")
def team_with_schedule_members():
    team = TeamPool(id="team_1", name="Core QA")
    john = Resource(
        id="res_1",
        resource_type=ResourceType.NAMED,
        name="John Doe",
        role_type="QA Manager",
        weekly_capacity_hours=40,
        cost_per_hour=75,
        team_memberships={"team_1": 0.5},
    )
    weekend = Resource(
        id="res_2",
        resource_type=ResourceType.GENERIC,
        name="Weekend QA",
        role_type="QA",
        weekly_capacity_hours=40,
        cost_per_hour=75,
        schedule_pattern=SchedulePattern.WEEKEND_ONLY,
        daily_capacity_hours=dict(zip(DAYS, [0, 0, 0, 0, 0, 12, 12])),
        team_memberships={"team_1": 0.25},
    )
    
    return {'team': team, 'john': john, 'weekend': weekend, 'members': [john, weekend]}


@then("daily capacity should be calculated correctly per day")
def check_team_daily_capacity(team_with_schedule_members):
    team = team_with_schedule_members['team']
    members = team_with_schedule_members['members']
    daily = team.calculate_daily_capacity(members)
    expected = [4, 4, 4, 4, 4, 3, 3]
    actual = list(daily.values())
    assert actual == expected


@then("effective capacity should be calculated correctly for team daily split")
def check_team_effective_capacity(team_with_schedule_members):
    team = team_with_schedule_members['team']
    members = team_with_schedule_members['members']
    assert team.calculate_effective_capacity(members) == 26


# SCENARIO: Fixed team uses its own daily schedule
@given("a fixed team with continuous schedule", target_fixture="fixed_team_schedule")
def fixed_team_schedule():
    return TeamPool(
        id="team_1",
        name="Operations",
        is_fixed_capacity=True,
        schedule_pattern=SchedulePattern.CONTINUOUS,
        fixed_daily_hours=dict.fromkeys(DAYS, 24)
    )


@then("daily capacity should use the team schedule")
def check_fixed_team_daily_capacity(fixed_team_schedule):
    expected = [24] * 7
    actual = list(fixed_team_schedule.calculate_daily_capacity([]).values())
    assert actual == expected


@then("effective capacity should be calculated correctly for fixed team")
def check_fixed_team_effective_capacity(fixed_team_schedule):
    assert fixed_team_schedule.calculate_effective_capacity([]) == 168


@then("fixed FTE should be calculated correctly")
def check_fixed_team_fte(fixed_team_schedule):
    assert fixed_team_schedule.fixed_fte == 4.2


# SCENARIO: Generic placeholder names increment by role
@given("a resource repository with generic resources", target_fixture="repository_with_generics")
def repository_with_generics():
    repository = ResourceRepository()
    repository.add_resource(Resource(
        id="generic_1",
        resource_type=ResourceType.GENERIC,
        name="DevOps Placeholder #1",
        role_type="DevOps",
        weekly_capacity_hours=40,
        cost_per_hour=75,
    ))
    return repository


@then("the next name should be incremented")
def check_next_devops_name(repository_with_generics):
    next_name = repository_with_generics.next_placeholder_name("DevOps")
    assert next_name == "DevOps Placeholder #2"


@then("the next name should start from 1")
def check_next_qa_name(repository_with_generics):
    next_name = repository_with_generics.next_placeholder_name("QA")
    assert next_name == "QA Placeholder #1"


# SCENARIO: Resource operations are logged
@given("a resource repository", target_fixture="repository_for_logging")
def repository_for_logging():
    return ResourceRepository()


@then("operations should be logged correctly")
def check_operations_logged(repository_for_logging, caplog):
    repo = repository_for_logging
    resource = Resource(
        id="res_1",
        resource_type=ResourceType.NAMED,
        name="John Doe",
        role_type="QA Manager",
        weekly_capacity_hours=40,
        cost_per_hour=75,
    )
    team = TeamPool(id="team_1", name="Core QA")
    
    with caplog.at_level(logging.INFO, logger="gantt_app.core.resource_model"):
        repo.add_resource(resource)
        repo.add_team(team)
        repo.set_team_allocation(resource.id, team.id, 50)
        repo.remove_resource(resource.id)
        repo.remove_team(team.id)

    messages = caplog.messages
    assert "Added named resource 'John Doe' (res_1)" in messages
    assert "Added resource team 'Core QA' (team_1)" in messages
    assert "Set resource res_1 allocation to team team_1 to 50.0%" in messages
    assert "Removed resource 'John Doe' (res_1)" in messages
    assert "Removed resource team 'Core QA' (team_1)" in messages


# SCENARIO: Legacy resource gains a standard daily schedule
@given("a legacy resource without schedule pattern", target_fixture="legacy_resource_dict")
def legacy_resource_dict():
    resource = Resource(
        id="res_1",
        resource_type=ResourceType.NAMED,
        name="John Doe",
        role_type="QA Manager",
        weekly_capacity_hours=40,
        cost_per_hour=75,
    )
    data = resource.to_dict()
    data.pop("schedule_pattern")
    data.pop("daily_capacity_hours")
    return data


@then("it should default to STANDARD schedule pattern")
def check_legacy_schedule_default(legacy_resource_dict):
    deserialized_resource = Resource.from_dict(legacy_resource_dict)
    assert deserialized_resource.schedule_pattern is SchedulePattern.STANDARD


@then("daily capacity hours should be set correctly")
def check_legacy_daily_capacity(legacy_resource_dict):
    deserialized_resource = Resource.from_dict(legacy_resource_dict)
    expected = [8, 8, 8, 8, 8, 0, 0]
    actual = list(deserialized_resource.daily_capacity_hours.values())
    assert actual == expected


# SCENARIO: Repository persists and loads resources and teams
@given("a resource repository with resources and teams for persistence test", target_fixture="repository_for_persistence")
def repository_for_persistence():
    directory = tempfile.mkdtemp()
    path = Path(directory) / "resources.json"
    repository = ResourceRepository(str(path))
    repository.add_resource(Resource(
        id="res_1",
        resource_type=ResourceType.NAMED,
        name="John Doe",
        role_type="QA Manager",
        weekly_capacity_hours=40,
        cost_per_hour=75,
        assigned_project_ids=["Project A"]
    ))
    repository.add_team(TeamPool(id="team_1", name="Core QA"))
    repository.set_team_allocation("res_1", "team_1", 25)
    
    repository.save_to_file()
    return {'path': path, 'repository': repository}


@then("resources should be preserved")
def check_resources_preserved(repository_for_persistence):
    repo_dict = repository_for_persistence
    path = repo_dict['path']
    loaded = ResourceRepository(str(path))
    loaded.load_from_file()
    original = repo_dict['repository']
    assert loaded.resources == original.resources


@then("teams should be preserved")
def check_teams_preserved(repository_for_persistence):
    repo_dict = repository_for_persistence
    path = repo_dict['path']
    loaded = ResourceRepository(str(path))
    loaded.load_from_file()
    original = repo_dict['repository']
    assert loaded.teams == original.teams


@then("resource types should be preserved")
def check_resource_types_preserved(repository_for_persistence):
    path = repository_for_persistence['path']
    saved_data = json.loads(path.read_text(encoding="utf-8"))
    assert saved_data["resources"][0]["resource_type"] == "named"


# SCENARIO: Repository rejects non object or malformed sections
@given("malformed repository files", target_fixture="malformed_files")
def malformed_files():
    directory = tempfile.mkdtemp()
    path = Path(directory) / "resources.json"
    repository = ResourceRepository(str(path))
    
    files = []
    for contents in ("[]", '{"resources": {}}', '{"resources": [{}]}'):
        path.write_text(contents, encoding="utf-8")
        files.append(str(path))
    
    return {'repository': repository, 'files': files}


@then("a ValueError should be raised for malformed file")
def check_malformed_file_raises_error(malformed_files):
    repo = malformed_files['repository']
    # Try to load the first malformed file
    repo.filepath.write_text("[]", encoding="utf-8")
    with pytest.raises(ValueError):
        repo.load_from_file()


# SCENARIO: Missing repository file loads an empty pool
@given("a resource repository with missing file", target_fixture="repository_with_missing_file")
def repository_with_missing_file():
    with tempfile.TemporaryDirectory() as directory:
        repository = ResourceRepository(Path(directory) / "missing.json")
        repository.add_resource(Resource(
            id="res_1",
            resource_type=ResourceType.NAMED,
            name="John Doe",
            role_type="QA Manager",
            weekly_capacity_hours=40,
            cost_per_hour=75,
        ))
        return repository


@then("resources should be empty")
def check_missing_file_resources_empty(repository_with_missing_file):
    repo = repository_with_missing_file
    repo.load_from_file()
    assert repo.resources == {}


@then("teams should be empty")
def check_missing_file_teams_empty(repository_with_missing_file):
    repo = repository_with_missing_file
    repo.load_from_file()
    assert repo.teams == {}


# SCENARIO: Material round trip preserves the sheet's fields
@given("a material resource with label initials group rate accrual and code",
       target_fixture="material_resource")
def material_resource():
    return MaterialResource(
        id="mat_1", name="Concrete", material_label="Bags",
        initials="CONC", group="Building Supplies", cost_per_unit=12.5,
        accrue_at=AccrueAt.START, code="CBS-01")


@when("serialized to dict and deserialized back as material",
      target_fixture="restored_material")
def serialize_deserialize_material(material_resource):
    return MaterialResource.from_dict(material_resource.to_dict())


@then("the restored material should equal the original")
def check_restored_material_equals_original(restored_material,
                                            material_resource):
    assert restored_material == material_resource


# SCENARIO: Material rejects a negative standard rate
@when("a material with a negative standard rate is built",
      target_fixture="material_error")
def build_negative_rate_material():
    try:
        MaterialResource(id="mat_1", name="Concrete", cost_per_unit=-1)
    except ValueError as error:
        return error
    return None


@then("a ValueError was raised for the material")
def check_material_error(material_error):
    assert isinstance(material_error, ValueError)


# SCENARIO: Material requires a name
@when("a material with an empty name is built", target_fixture="material_error")
def build_nameless_material():
    try:
        MaterialResource(id="mat_1", name="")
    except ValueError as error:
        return error
    return None


# SCENARIO: An unknown accrue at value reads as prorated
@when("a material dict with an unknown accrue at value is loaded",
      target_fixture="loaded_material")
def load_unknown_accrue_material():
    return MaterialResource.from_dict(
        {"id": "mat_1", "name": "Fuel", "accrue_at": "Whenever"})


@then("the material accrual should be prorated")
def check_material_accrual_prorated(loaded_material):
    assert loaded_material.accrue_at == AccrueAt.PRORATED


# SCENARIO: Repository persists and loads materials
@given("a resource repository with a material for persistence test",
       target_fixture="repository_with_material")
def repository_with_material():
    directory = tempfile.mkdtemp()
    path = Path(directory) / "resources.json"
    repository = ResourceRepository(str(path))
    repository.add_material(MaterialResource(
        id="mat_1", name="Concrete", material_label="Bags",
        cost_per_unit=12.5))
    repository.save_to_file()
    return {'path': path, 'repository': repository}


@then("materials should be preserved")
def check_materials_preserved(repository_with_material):
    loaded = ResourceRepository(str(repository_with_material['path']))
    loaded.load_from_file()
    original = repository_with_material['repository']
    assert loaded.materials == original.materials


# SCENARIO: A file without a materials section loads an empty material pool
@when("a repository dict without a materials section is loaded",
      target_fixture="legacy_repository")
def load_legacy_repository():
    return ResourceRepository.from_dict({'resources': [], 'teams': []})


@then("the materials pool should be empty")
def check_materials_empty(legacy_repository):
    assert legacy_repository.materials == {}


# SCENARIO: A saved project keeps its material pool
@given("a project holding a material resource",
       target_fixture="material_project")
def material_project():
    from gantt_app.core.models import Project
    project = Project(name="Materials")
    project.resource_repository.add_material(MaterialResource(
        id="mat_1", name="Lumber", material_label="Linear Feet",
        cost_per_unit=3.5))
    return project


@when("the project is saved to a dict and read back",
      target_fixture="restored_project")
def save_read_project(material_project):
    from gantt_app.core.models import Project
    return Project.from_dict(material_project.to_dict())


@then("the material should still be in its pool")
def check_project_material(restored_project):
    materials = restored_project.resource_repository.materials
    assert materials["mat_1"].name == "Lumber"
    assert materials["mat_1"].material_label == "Linear Feet"


# SCENARIO: Material units parse a fixed quantity / a daily rate / reject
@when(parsers.parse('the material units "{units}" are parsed'),
      target_fixture="parsed_units")
def parse_units(units):
    return parse_material_units(units)


@then(parsers.parse("the parsed units should be {quantity:f} with no period"))
def check_fixed_units(parsed_units, quantity):
    assert parsed_units == (quantity, None)


@then(parsers.parse('the parsed units should be {quantity:f} per "{period}"'))
def check_rate_units(parsed_units, quantity, period):
    assert parsed_units == (quantity, period)


@when(parsers.parse('the malformed material units "{units}" are parsed'),
      target_fixture="units_error")
def parse_bad_units(units):
    try:
        parse_material_units(units)
        return None
    except ValueError as error:
        return error


@then("a ValueError was raised for the units")
def check_units_error(units_error):
    assert units_error is not None


# SCENARIO: fixed vs rate-based quantity over task duration
@given(parsers.parse('a material assignment of "{units}" on a ten-day task'),
       target_fixture="material_assignment")
def ten_day_material_assignment(units):
    material = MaterialResource(id="mat_t", name="Fuel",
                                material_label="gallons",
                                cost_per_unit=3.5)
    return {"material": material, "units": units, "duration": 10.0}


@then(parsers.parse("the consumed quantity should be {quantity:f}"))
def check_consumed(material_assignment, quantity):
    assert material_quantity(material_assignment["units"],
                             material_assignment["duration"]) == quantity


@then("the assignment cost should be quantity times the standard rate")
def check_assignment_cost(material_assignment):
    expected = (material_quantity(material_assignment["units"],
                                  material_assignment["duration"])
                * material_assignment["material"].cost_per_unit)
    assert material_assignment_cost(
        material_assignment["units"], material_assignment["material"],
        material_assignment["duration"]) == expected


# SCENARIO: material assignments stay out of the effort engine
@given("a task with a work assignment and a material assignment",
       target_fixture="mixed_task")
def mixed_task():
    from gantt_app.core.models import Task
    task = Task(id="t_mix", name="Mix",
                start_date=datetime(2026, 1, 5), duration=4)
    task.resource_assignments = [
        {"resource_id": "res_1", "estimated_hours": 16.0,
         "resource_split": 100.0},
        {"resource_id": "mat_1", "kind": "material", "units": "5/d"},
    ]
    return task


@when("the effort state is built and written back",
      target_fixture="effort_state")
def build_write_effort(mixed_task):
    from gantt_app.core import effort
    state = effort.state_from_task(mixed_task)
    effort.write_state_to_task(state, mixed_task)
    return state


@then("the state should hold only the work assignment")
def check_effort_filtered(effort_state):
    assert len(effort_state.assignments) == 1
    assert effort_state.assignments[0].resource_id == "res_1"
    assert effort_state.work == 16.0


@then("the material assignment should be untouched")
def check_material_untouched(mixed_task):
    assert mixed_task.resource_assignments[1] == {
        "resource_id": "mat_1", "kind": "material", "units": "5/d"}


# SCENARIO: task cost includes material consumption
@given('a task with a "5/d" material assignment at fifty a unit',
       target_fixture="costed_task")
def costed_task():
    from gantt_app.core.models import Task
    repository = ResourceRepository()
    repository.add_material(MaterialResource(
        id="mat_c", name="Fuel", material_label="gallons",
        cost_per_unit=50.0))
    task = Task(id="t_cost", name="Generator",
                start_date=datetime(2026, 1, 5), duration=1)
    task.resource_assignments = [
        {"resource_id": "mat_c", "kind": "material", "units": "5/d"}]
    return {"task": task, "repository": repository}


@when("the task cost is computed", target_fixture="task_cost")
def compute_cost(costed_task):
    from gantt_app.core.baselines import _task_cost
    return _task_cost(costed_task["task"], costed_task["repository"])


@then(parsers.parse("the cost should be {cost:f}"))
def check_task_cost(task_cost, cost):
    assert task_cost == cost


# SCENARIO: a task dict keeps its material assignment
@given("a task carrying a material assignment", target_fixture="assigned_task")
def assigned_task():
    from gantt_app.core.models import Task
    task = Task(id="t_ser", name="Pour",
                start_date=datetime(2026, 1, 5), duration=4)
    task.resource_assignments = [
        {"resource_id": "mat_s", "kind": "material", "units": "20"}]
    return task


@when("the task is saved to a dict and read back",
      target_fixture="restored_task")
def save_read_task(assigned_task):
    from gantt_app.core.models import Task
    return Task.from_dict(assigned_task.to_dict())


@then("the restored assignment should still be a material with its units")
def check_restored_assignment(restored_task):
    assignment = restored_task.resource_assignments[0]
    assert assignment["resource_id"] == "mat_s"
    assert assignment["kind"] == "material"
    assert assignment["units"] == "20"


# SCENARIO: a work resource carries the sheet's cost fields
@given("a named resource with overtime cost per use and accrual",
       target_fixture="costed_resource")
def costed_resource():
    return Resource(
        id="res_cost", name="Senior Dev",
        resource_type=ResourceType.NAMED, role_type="Developer",
        cost_per_hour=50.0, overtime_rate=75.0, cost_per_use=25.0,
        accrue_at=AccrueAt.START)


@when("the resource is serialized and read back",
      target_fixture="restored_resource")
def save_read_resource(costed_resource):
    return Resource.from_dict(costed_resource.to_dict())


@then("the overtime rate cost per use and accrual should be preserved")
def check_cost_fields(restored_resource):
    assert restored_resource.overtime_rate == 75.0
    assert restored_resource.cost_per_use == 25.0
    assert restored_resource.accrue_at == AccrueAt.START


# SCENARIO: a resource file without the cost fields takes the defaults
@when("a legacy resource dict without cost fields is loaded",
      target_fixture="legacy_resource")
def load_legacy_resource():
    data = Resource(
        id="res_old", name="Old", resource_type=ResourceType.NAMED,
        role_type="x", cost_per_hour=50.0, overtime_rate=75.0,
        cost_per_use=25.0, accrue_at=AccrueAt.START).to_dict()
    for key in ("overtime_rate", "cost_per_use", "accrue_at"):
        del data[key]
    return Resource.from_dict(data)


@then("the resource should default to no overtime no use fee and prorated")
def check_cost_defaults(legacy_resource):
    assert legacy_resource.overtime_rate == 0.0
    assert legacy_resource.cost_per_use == 0.0
    assert legacy_resource.accrue_at == AccrueAt.PRORATED


# SCENARIO: a resource rejects a negative overtime rate
@when("a resource with a negative overtime rate is built",
      target_fixture="resource_error")
def build_bad_resource():
    try:
        Resource(id="res_bad", name="Bad",
                 resource_type=ResourceType.NAMED, role_type="x",
                 overtime_rate=-5.0)
        return None
    except ValueError as error:
        return error


@then("a ValueError was raised for the resource")
def check_resource_error(resource_error):
    assert resource_error is not None


# SCENARIO: max units is the capacity read as a percentage
@given("a half-time named resource", target_fixture="halftime_resource")
def halftime_resource():
    return Resource(id="res_half", name="Half",
                    resource_type=ResourceType.NAMED, role_type="x",
                    weekly_capacity_hours=20.0)


@then(parsers.parse("the max units should be {percent:f}"))
def check_max_units(halftime_resource, percent):
    assert halftime_resource.max_units == percent


# SCENARIO: assignment cost splits overtime and charges the use fee
@given("a resource at fifty an hour seventy-five overtime and "
       "twenty-five per use", target_fixture="rated_repo")
def rated_repo():
    repository = ResourceRepository()
    repository.add_resource(Resource(
        id="res_r", name="Rated", resource_type=ResourceType.NAMED,
        role_type="x", cost_per_hour=50.0, overtime_rate=75.0,
        cost_per_use=25.0))
    return repository


@given("a ten-hour assignment with two overtime hours",
       target_fixture="rated_task")
def rated_task(rated_repo):
    from gantt_app.core.models import Task
    task = Task(id="t_r", name="Rated task",
                start_date=datetime(2026, 1, 5), duration=2)
    task.resource_assignments = [
        {"resource_id": "res_r", "estimated_hours": 10.0,
         "resource_split": 100.0, "overtime_hours": 2.0}]
    return task


@when("the task cost is computed for it", target_fixture="rated_cost")
def compute_rated_cost(rated_repo, rated_task):
    from gantt_app.core.baselines import _task_cost
    return _task_cost(rated_task, rated_repo)


@then(parsers.parse("the rated cost should be {cost:f}"))
def check_rated_cost(rated_cost, cost):
    # (10 - 2) x 50 + 2 x 75 + 25 = 575
    assert rated_cost == cost

# SCENARIO: Cost resource round trip preserves the sheet's fields
@given("a cost resource with initials group accrual and code",
       target_fixture="cost_resource")
def cost_resource():
    return CostResource(
        id="cost_1", name="Flight", initials="FLT",
        group="Travel", accrue_at=AccrueAt.END, code="TRV-01")


@when("serialized to dict and deserialized back as cost",
      target_fixture="restored_cost")
def serialize_deserialize_cost(cost_resource):
    return CostResource.from_dict(cost_resource.to_dict())


@then("the restored cost resource should equal the original")
def check_restored_cost_equals_original(restored_cost, cost_resource):
    assert restored_cost == cost_resource


# SCENARIO: Cost resource requires a name
@when("a cost resource with an empty name is built",
      target_fixture="cost_error")
def build_nameless_cost():
    try:
        CostResource(id="cost_1", name="")
    except ValueError as error:
        return error
    return None


@then("a ValueError was raised for the cost resource")
def check_cost_error(cost_error):
    assert isinstance(cost_error, ValueError)


# SCENARIO: An unknown cost accrue at value reads as prorated
@when("a cost dict with an unknown accrue at value is loaded",
      target_fixture="loaded_cost")
def load_unknown_accrue_cost():
    return CostResource.from_dict(
        {"id": "cost_1", "name": "Permit", "accrue_at": "Whenever"})


@then("the cost accrual should be prorated")
def check_cost_accrual_prorated(loaded_cost):
    assert loaded_cost.accrue_at == AccrueAt.PRORATED


# SCENARIO: Repository persists and loads cost resources
@given("a resource repository with a cost resource for persistence test",
       target_fixture="repository_with_cost")
def repository_with_cost():
    directory = tempfile.mkdtemp()
    path = Path(directory) / "resources.json"
    repository = ResourceRepository(str(path))
    repository.add_cost(CostResource(id="cost_1", name="Flight"))
    repository.save_to_file()
    return {'path': path, 'repository': repository}


@then("cost resources should be preserved")
def check_costs_preserved(repository_with_cost):
    loaded = ResourceRepository(str(repository_with_cost['path']))
    loaded.load_from_file()
    original = repository_with_cost['repository']
    assert loaded.costs == original.costs


# SCENARIO: A file without a costs section loads an empty cost pool
@when("a repository dict without a costs section is loaded",
      target_fixture="legacy_cost_repository")
def load_legacy_cost_repository():
    return ResourceRepository.from_dict({'resources': [], 'teams': []})


@then("the costs pool should be empty")
def check_costs_empty(legacy_cost_repository):
    assert legacy_cost_repository.costs == {}


# SCENARIO: A saved project keeps its cost pool
@given("a project holding a cost resource", target_fixture="cost_project")
def cost_project():
    from gantt_app.core.models import Project
    project = Project(name="Costs")
    project.resource_repository.add_cost(
        CostResource(id="cost_1", name="Permit Fee", group="Fees"))
    return project


@then("the cost resource should still be in its pool")
def check_project_cost(restored_cost_project):
    costs = restored_cost_project.resource_repository.costs
    assert costs["cost_1"].name == "Permit Fee"
    assert costs["cost_1"].group == "Fees"


# SCENARIO: A task's cost is the amounts on its cost assignments
@given("a task with two assignments of the same cost resource",
       target_fixture="cost_ctx")
def task_with_two_cost_assignments():
    from gantt_app.core.models import Task
    repository = ResourceRepository()
    repository.add_cost(CostResource(id="cost_f", name="Flight"))
    task = Task(id="t_c", name="Travel",
                start_date=datetime(2026, 1, 5), duration=2)
    # Two expense lines for one resource: Flight for two travellers.
    task.resource_assignments = [
        {"resource_id": "cost_f", "kind": "cost",
         "cost": 300.0, "actual_cost": 0.0},
        {"resource_id": "cost_f", "kind": "cost",
         "cost": 350.0, "actual_cost": 0.0}]
    return {'task': task, 'repository': repository}


# SCENARIO: A cost assignment ignores the task's duration
@given("a cost assignment of 300 on a ten-day task",
       target_fixture="cost_ctx")
def cost_assignment_on_long_task():
    from gantt_app.core.models import Task
    repository = ResourceRepository()
    repository.add_cost(CostResource(id="cost_h", name="Hotel"))
    task = Task(id="t_h", name="Stay",
                start_date=datetime(2026, 1, 5), duration=10)
    task.resource_assignments = [
        {"resource_id": "cost_h", "kind": "cost",
         "cost": 300.0, "actual_cost": 0.0}]
    return {'task': task, 'repository': repository}


@when("the cost task cost is computed", target_fixture="cost_total")
def compute_cost_task_cost(cost_ctx):
    from gantt_app.core.baselines import _task_cost
    return _task_cost(cost_ctx['task'], cost_ctx['repository'])


@then(parsers.parse("the cost total should be {cost:f}"))
def check_cost_total(cost_total, cost):
    assert cost_total == cost


# SCENARIO: A summary task's cost rolls up its children
@given("a phase whose child carries a cost assignment",
       target_fixture="cost_project_ctx")
def phase_with_cost_child():
    from gantt_app.core.models import Project, Task
    project = Project(name="Rollup")
    project.resource_repository.add_cost(
        CostResource(id="cost_f", name="Flight"))
    phase = Task(id="p1", name="Phase",
                 start_date=datetime(2026, 1, 5), duration=10,
                 task_type="Phase")
    child = Task(id="c1", name="Travel",
                 start_date=datetime(2026, 1, 5), duration=2,
                 parent_task_id="p1")
    child.resource_assignments = [
        {"resource_id": "cost_f", "kind": "cost",
         "cost": 300.0, "actual_cost": 0.0},
        {"resource_id": "cost_f", "kind": "cost",
         "cost": 350.0, "actual_cost": 0.0}]
    project.add_task(phase)
    project.add_task(child)
    return project


@when("the rolled-up costs are computed", target_fixture="rolled_costs")
def compute_rolled_costs(cost_project_ctx):
    from gantt_app.core.baselines import rolled_task_costs
    return rolled_task_costs(cost_project_ctx)


@then(parsers.parse("the phase cost should be {cost:f}"))
def check_phase_cost(rolled_costs, cost):
    assert rolled_costs["p1"] == cost


@when("the cost project is saved to a dict and read back",
      target_fixture="restored_cost_project")
def save_read_cost_project(cost_project):
    from gantt_app.core.models import Project
    return Project.from_dict(cost_project.to_dict())


# ------------------------------------------------------------------
# team workload, material and cost stores
# ------------------------------------------------------------------

@given('a team with one member at full allocation', target_fixture='teamctx')
def team_full():
    from types import SimpleNamespace
    from gantt_app.core.resource_model import (
        Resource, ResourceType, TeamPool)
    member = Resource(id='r1', name='Anna', role_type='Dev',
                      resource_type=ResourceType.NAMED)
    member.team_memberships['team1'] = 1.0
    team = TeamPool(id='team1', name='Platform')
    return SimpleNamespace(team=team, member=member, ratio=1.0)


@given('a team with one member at half allocation', target_fixture='teamctx')
def team_half():
    from types import SimpleNamespace
    from gantt_app.core.resource_model import (
        Resource, ResourceType, TeamPool)
    member = Resource(id='r1', name='Anna', role_type='Dev',
                      resource_type=ResourceType.NAMED)
    member.team_memberships['team1'] = 0.5
    team = TeamPool(id='team1', name='Platform')
    return SimpleNamespace(team=team, member=member, ratio=0.5)


@when("the team's workload status is worked out for an overloaded day")
def workload_status(teamctx):
    capacities = teamctx.team.calculate_daily_capacity([teamctx.member])
    day = next(iter(capacities), '2026-01-05')
    teamctx.status = teamctx.team.workload_status(
        [teamctx.member], {day: capacities.get(day, 0.0) + 10.0})
    teamctx.day = day


@then('that day reads overallocated')
def check_overallocated(teamctx):
    assert teamctx.status[teamctx.day]['overallocated'] is True


@when("the member's contribution is asked for")
def contribution(teamctx):
    teamctx.contribution = teamctx.team.member_contribution(teamctx.member)


@then('the daily hours are halved')
def check_halved(teamctx):
    full = teamctx.member.daily_capacity_hours
    for day, hours in teamctx.contribution.items():
        assert hours == full.get(day, 0.0) * 0.5


@given('a bare resource repository', target_fixture='repox')
def repository():
    from types import SimpleNamespace
    from gantt_app.core.resource_model import ResourceRepository
    return SimpleNamespace(repo=ResourceRepository())


@when('a material is added and then removed')
def material_roundtrip(repox):
    from gantt_app.core.resource_model import MaterialResource
    repox.repo.add_material(MaterialResource(id='m1', name='Cement'))
    repox.repo.remove_material('m1')


@then('the material store is empty')
def materials_empty(repox):
    assert repox.repo.materials == {}


@when('a cost resource is added and then removed')
def cost_roundtrip(repox):
    from gantt_app.core.resource_model import CostResource
    repox.repo.add_cost(CostResource(id='c1', name='Flight'))
    repox.repo.remove_cost('c1')


@then('the cost store is empty')
def costs_empty(repox):
    assert repox.repo.costs == {}


@when('an allocation is set for a resource that is not there')
def bad_allocation(repox):
    try:
        repox.repo.set_team_allocation('nobody', 'noteam', 50.0)
        repox.error = None
    except KeyError as error:
        repox.error = error


@then('a KeyError is raised')
def keyerror(repox):
    assert repox.error is not None
