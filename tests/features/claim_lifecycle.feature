@regression
Feature: Claim lifecycle
  Employees submit reimbursement claims, their manager approves or rejects
  them, and finance pays the approved ones.

  Background:
    Given the demo data is loaded

  @P1 @submit
  Scenario: An employee submits a valid meal claim
    Given I am logged in as the employee
    When I submit a "meal" claim of 75000
    Then the response status is 201
    And the claim status is "submitted"

  @P2 @submit
  Scenario Outline: Invalid claims are refused
    Given I am logged in as the employee
    When I submit a "<category>" claim of <amount>
    Then the response status is 400
    And the error code is "<code>"
    And 0 claims are saved

    Examples:
      | category      | amount | code             |
      | meal          | 0      | invalid_amount   |
      | travel-abroad | 50000  | unknown_category |

  @P2 @submit
  Scenario: A claim dated in the future is refused
    Given I am logged in as the employee
    When I submit a "meal" claim of 50000 dated tomorrow
    Then the error code is "future_date"

  @P1 @approval
  Scenario: The manager approves a team claim
    Given andi has a submitted "transport" claim of 200000
    And I am logged in as the manager
    When I approve the claim with note "Looks fine"
    Then the response status is 200
    And the claim status is "approved"

  @P1 @approval
  Scenario: A rejection needs a reason
    Given andi has a submitted "transport" claim of 200000
    And I am logged in as the manager
    When I reject the claim without a note
    Then the error code is "note_required"
    And the stored claim status is "submitted"

  @P1 @payment
  Scenario: Finance pays an approved claim
    Given andi has an approved "meal" claim of 90000
    And I am logged in as the finance officer
    When I pay the claim
    Then the claim status is "paid"

  @P2 @access
  Scenario: Another employee can't see someone else's claim
    Given andi has a submitted "meal" claim of 50000
    And I am logged in as the other employee
    When I open the claim
    Then the response status is 404
