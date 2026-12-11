@regression
Feature: Synthetic transaction check
  A probe account buys a top-up for every partner × route × payment type.
  A failure opens an alert for ops; the alert closes when the check passes again.

  Background:
    Given the demo data is loaded

  @P1 @synthetic
  Scenario: Everything works
    When the synthetic check runs
    Then the synthetic check finds 0 failures
    And the synthetic result for "mitra-a" via "ussd" with "ewallet" is "na"
    And no synthetic check alert is open

  @P1 @synthetic @outage
  Scenario: A partner outage triggers an alert
    Given partner "mitra-b" is down
    When the synthetic check runs
    Then the synthetic check finds 11 failures
    And the synthetic result for "mitra-b" via "outlet" with "pulsa" is "failed"
    And the synthetic result for "mitra-a" via "outlet" with "pulsa" is "ok"
    And a synthetic check alert is open

  @P1 @synthetic @outage
  Scenario: The alert closes when the partner is back
    Given partner "mitra-b" is down
    And the synthetic check runs
    When partner "mitra-b" is back up
    And the synthetic check runs again
    Then the synthetic check finds 0 failures
    And no synthetic check alert is open
