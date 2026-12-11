@regression
Feature: Top-up
  A player buys a top-up package through a route (channel) and pays with a payment type.

  Background:
    Given the demo data is loaded

  @P1 @top-up
  Scenario: A player tops up with e-wallet in the app
    Given I am logged in as the player
    When I buy "nq-300" via "app" with "ewallet"
    Then the response status is 201
    And the order status is "delivered"
    And a voucher code is given

  @P1 @top-up
  Scenario: Paying with the store balance takes the price
    Given andi has a store balance of 20000
    And I am logged in as the player
    When I buy "nq-60" via "web" with "balance"
    Then the order status is "delivered"
    And andi has a store balance of 5000

  @P2 @top-up
  Scenario Outline: Orders that break a rule are refused
    Given I am logged in as the player
    When I buy "<product>" via "<channel>" with "<method>"
    Then the response status is 400
    And the error code is "<code>"
    And 0 orders are saved

    Examples:
      | product | channel | method  | code                             |
      | nq-1500 | app     | pulsa   | payment_limit_exceeded           |
      | kk-100  | ussd    | ewallet | payment_not_available_on_channel |
      | nq-300  | app     | balance | insufficient_balance             |

  @P1 @outage
  Scenario: A partner outage fails the order without taking money
    Given partner "mitra-a" is down
    And I am logged in as the player
    When I buy "nq-60" via "app" with "balance"
    Then the order status is "failed"
    And the failure reason is "partner_timeout"
    And andi has a store balance of 50000

  @P2 @access
  Scenario: Another player can't see someone else's order
    Given andi has bought "kk-100" via "app" with "pulsa"
    And I am logged in as the other player
    When I open the order
    Then the response status is 404

  @P2 @access
  Scenario: Ops sees all orders
    Given andi has bought "kk-100" via "app" with "pulsa"
    And I am logged in as the ops agent
    When I list orders with scope "all"
    Then the list has 1 orders
