@regression
Feature: Promo codes
  A promo code gives cashback to the store balance after a delivered top-up.

  Background:
    Given the demo data is loaded

  @P1 @promo
  Scenario: A promo gives cashback
    Given I am logged in as the player
    When I buy "nq-300" via "app" with "ewallet" using promo "HEMAT10"
    Then the response status is 201
    And the order status is "delivered"
    And the cashback is 7000
    And andi has a store balance of 57000

  @P2 @promo
  Scenario: The cashback is capped
    Given I am logged in as the player
    When I buy "nq-1500" via "app" with "va" using promo "HEMAT10"
    Then the cashback is 10000

  @P2 @promo
  Scenario Outline: Promo rules refuse the order
    Given I am logged in as the player
    When I buy "<product>" via "app" with "ewallet" using promo "<promo>"
    Then the response status is 400
    And the error code is "<code>"

    Examples:
      | product | promo   | code               |
      | nq-60   | HEMAT10 | promo_min_purchase |
      | nq-300  | LAMA50  | promo_expired      |
      | nq-300  | GRATIS  | unknown_promo      |

  @P2 @promo
  Scenario: The quota runs out
    Given promo "KILAT20" has a quota of 1
    And eka has bought "kk-100" via "app" with "pulsa" using promo "KILAT20"
    And I am logged in as the player
    When I buy "kk-100" via "app" with "pulsa" using promo "KILAT20"
    Then the error code is "promo_quota_exhausted"
    And promo "KILAT20" has 1 claims

  @P1 @promo @outage
  Scenario: A failed top-up doesn't use the promo
    Given the "ewallet" payment type is down
    And I am logged in as the player
    When I buy "nq-300" via "app" with "ewallet" using promo "HEMAT10"
    Then the order status is "failed"
    And the cashback is 0
    And promo "HEMAT10" has 0 claims
