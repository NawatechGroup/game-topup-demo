@regression
Feature: Refunds and settlement
  Ops refunds delivered orders to the store balance; finance checks the daily settlement.

  Background:
    Given the demo data is loaded

  @P1 @refund
  Scenario: Ops refunds a delivered order minus the cashback
    Given andi has bought "nq-300" via "app" with "ewallet" using promo "HEMAT10"
    And I am logged in as the ops agent
    When I refund the order with reason "Voucher tidak masuk"
    Then the response status is 200
    And the order status is "refunded"
    And the refund amount is 63000

  @P2 @refund
  Scenario: A refund needs a reason
    Given andi has bought "kk-100" via "app" with "pulsa"
    And I am logged in as the ops agent
    When I refund the order without a reason
    Then the error code is "reason_required"

  @P2 @refund
  Scenario: A player can't refund
    Given andi has bought "kk-100" via "app" with "pulsa"
    And I am logged in as the player
    When I refund the order with reason "Saya mau refund"
    Then the response status is 403
    And the error code is "not_ops"

  @P1 @settlement
  Scenario: Settlement leaves out synthetic orders
    Given andi has bought "nq-300" via "app" with "ewallet" using promo "HEMAT10"
    And probe has bought "kk-100" via "app" with "ewallet"
    And I am logged in as the finance officer
    When I open today's settlement
    Then the settlement net for "ewallet" is 63000
