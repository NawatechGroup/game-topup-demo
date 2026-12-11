@regression
Feature: Access and listing
  Who can see which claims, and how logins behave.

  Background:
    Given the demo data is loaded

  @P1 @access
  Scenario: The manager lists the team's claims
    Given andi has a submitted "meal" claim of 50000
    And I am logged in as the manager
    When I list claims with scope "team"
    Then the response status is 200
    And the list has 1 claims

  @P2 @access
  Scenario: An employee can't list all claims
    Given I am logged in as the employee
    When I list claims with scope "all"
    Then the response status is 403
    And the error code is "not_finance"

  @P2 @access
  Scenario: Anonymous users must log in
    Given I am not logged in
    When I submit a "meal" claim of 50000
    Then the response status is 401
    And the error code is "not_authenticated"

  @P2 @access
  Scenario: A real login works for an active account
    Given I am logged in as "eka"
    When I submit a "transport" claim of 80000 dated 3 days ago
    Then the response status is 201

  @P2 @submit
  Scenario: An inactive category can't be used
    Given the "medical" category is inactive
    And I am logged in as the employee
    When I submit a "medical" claim of 100000
    Then the error code is "unknown_category"

  @P2 @submit
  Scenario: A category limit can be set for a test
    Given the "meal" category has a limit of 200000
    And I am logged in as the employee
    When I submit a "meal" claim of 120000
    Then the response status is 201

  @P2 @approval
  Scenario: Approve and reject with notes
    Given eka has a submitted "meal" claim of 40000
    And I am logged in as the manager
    When I reject the claim with note "Receipt missing"
    Then the claim status is "rejected"
    And 1 claims are saved
