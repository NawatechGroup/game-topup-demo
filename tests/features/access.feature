@regression
Feature: Access and catalog
  Players, ops and finance log in with their own role and see the catalog.

  Background:
    Given the demo data is loaded

  @P1 @access
  Scenario: A player sees the catalog
    Given I am logged in as the player
    When I open the catalog
    Then the response status is 200
    And route "ussd" accepts only "pulsa"

  @P2 @access
  Scenario: Anonymous users must log in
    Given I am not logged in
    When I open the catalog
    Then the response status is 401
    And the error code is "not_authenticated"

  @P2 @access
  Scenario: A real login works for an active account
    Given I am logged in as "eka"
    When I open my profile
    Then the response status is 200
