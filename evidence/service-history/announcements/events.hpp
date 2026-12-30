#pragma once

// Forum number, game, subject, earlier practice, reported practice, effective time, qualification.
// A number prefixed with B refers to the linked BCH topic. Empty fields mean unstated.
inline constexpr char forum_events[] = R"MAP(
1|BTC Classic|Public introduction||The service accepts bets sent to addresses associated with different odds.|Operating by this post|The opening message was edited in November. The first observed individual return corresponds to a 21 April payment.
9|BTC Classic|Maximum stake||The available bankroll determines the maximum stake.|Current at posting|Static limits cannot be projected backwards.
35|BTC Classic|Small wagers||Small stakes let players try the game, though fees can be large relative to the bet.||Distinguish a network fee from a payout deduction.
60|BTC Classic|Payment recipient||The service pays back to the sending address.||A custodial wallet may control this address.
69|BTC Classic|Multiple targets||One transaction can pay several betting addresses.||A transaction is not necessarily a single wager.
71|BTC Classic|Default recipient||The default return goes to the first input address.||See the later custom recipient option.
83|BTC Classic|Examples of actual payouts||At threshold 24000 a 50 BTC win paid 135.41666666 BTC and a 25 BTC loss returned 0.10223388 BTC.|4 May 2012|Amounts copied by a player. These examples predate the change to 1%.
104|BTC Classic|Early menu||The copied menu lists 4.063x, 2.708x and 2.031x for thresholds 16000, 24000 and 32000. The minimum is 0.001 BTC and the listed edge 0.818%.|6 May 2012|The three rows are a player transcription.
105|BTC Classic|Maximum stake||The maximum varies with the payout multiplier and probability of winning.||Adjacent menu rows need not have monotone limits.
107|BTC Classic|Wallet recovery||Wallet rebuild to recover missed transactions.||A delay can affect which payouts are visible at a given time.
112|BTC Classic|Wallet recovery|Processing interrupted|The service resumes processing the backlog.||Recovery follows post 107.
170|BTC Classic|Delays||The operator reports delayed payments and work on a fix.||A promise of payment cannot establish the fate of an individual wager.
188|BTC Classic|Delays||The operator reports changes to payment processing after delays.||No payout amount specified.
198|BTC Classic|House edge|0.818%|1%|Announced 11 May 2012, no activation second stated|The maximum also changes as bets are processed. Gross win payments alone do not measure the total edge when losses also pay.
227|BTC Classic|Processing||The developer reports a new distributed transaction database.|16 May 2012|No new payout formula stated.
234|BTC Classic|House edge and deduction|1%|1.5% with a 0.0005 BTC charge for return payments. The post describes 97.5% for winners and 1% for losers.|17 May 2012, described as changed that day|The loss payment stated by the developer on 24 May was 0.5% before deductions. Do not equate these descriptions.
239|BTC Classic|Verification||The developer publishes a list of previous daily secrets and a transaction lookup.||Roll verification requires the appropriate secret.
243|BTC Classic|Win below stake||A 0.001 BTC bet at 1.009x pays 0.000509 BTC after the 0.0005 deduction.||A winning roll can yield a net loss.
246|BTC Classic|Fee attribution||A miner fee of 0.0024 BTC can accompany a deduction of just 0.0005 BTC from the player.||A transaction fee cannot be substituted for the bettor deduction.
249|BTC Classic|Lookup||Either transaction identifier or an address prefix can be used to find the bet.||Applies to the historical interface.
251|BTC Classic|Loss payment||The larger of one satoshi and 0.005 times stake less 50000 satoshis.|Documented by 24 May 2012|The developer gives the explicit formula. The post does not date its introduction.
252|BTC Classic|Custom recipient|Default return to first input|An additional 0.00543210 BTC output can specify the return address.|Announced 24 May 2012|543210 satoshis identifies the requested destination. Do not confuse it with the 5430-satoshi loss payments in 2013.
278|BTC Classic|Unconfirmed inputs||Pending inputs caused delays in subsequent transactions.||A block timestamp need not be the processing time.
300|BTC Classic|Unconfirmed inputs||The developer describes downstream problems when earlier transactions failed to confirm.||No new odds stated.
314|BTC Classic|Payout reconstruction|The player expected a different split between winning and losing bets.|At threshold 32768 the reported gross win and loss factors were 1.965 and 0.005.|Reported 8 June 2012|A player calculation agrees with the 1.5% expected house edge before fees.
400|BTC Classic|Confirmation policy||Wagers paying a network fee below 0.0005 BTC wait for confirmation.|Reported 13 June 2012|This is the incoming transaction fee.
419|BTC Classic|House edge|1.5%|3% temporarily|Imminent on 22 June 2012|No exact activation time given.
433|BTC progressive|Game launch||Progressive games accumulate a jackpot until a player wins.||Separate from fixed-multiplier games.
443|BTC Classic|Payout reconstruction||A player inferred a 0.005 loss factor and gross win multiplier (1-h-0.005*(1-p))/p, where h is the edge and p the win probability.|Reported 27 June 2012|An independent player calculation, not a quoted operator rule.
470|BTC progressive|Odds|Previous progressive calculation|Win probability now depends on the pot.||Applies only to progressive games.
472|BTC progressive|Odds||The developer reports probability bounds of 0.00001 and 0.01.||No Classic change.
478|BTC progressive|Odds||The confirmation block is used to calculate progressive odds.||No Classic change.
487|BTC Classic|Custom recipient||The operator confirms that a third address can receive the winnings.||Corroborates post 252.
499|BTC Classic|Game availability|Threshold 64000 listed|The developer reports removing this game temporarily at a 3% house edge.|By 2 July 2012|The threshold 64000 game is distinct from the 64000x prize at threshold 1. No processing cutoff is inferred.
526|BTC Classic|Win below stake||The developer explains a near-principal payment as a possible threshold 64000 win after fees.||The post does not establish when the game was relisted.
534|BTC Classic|House edge|3%|1.9%|Reported in force on 14 July 2012|The earlier 3% period is explicitly acknowledged.
551|BTC Classic|Maximum stake||Some bets can now reach 250 BTC.|17 July 2012|See the clarification in post 554.
554|BTC Classic|Maximum stake||The 250 BTC maximum applies only to some games and varies dynamically.||Do not impose a universal maximum.
555|BTC Classic|New thresholds||Thresholds 52000, 56000 and 60000 introduced, with JSON lookup.|Announced 20 July 2012|The first eligible payment for each of the three targets is dated 19 July UTC.
556|BTC Classic|API||New transaction lookup API and more detailed JSON output.||Historical interface.
664|BTC ownership|Share offering||The founder announces shares and links the separate securities thread.|Dated 19 August in a post displayed on 20 August 2012|Corporate event. Separate from gaming odds.
706|BTC Classic|Transaction tracking||The developer describes a status error affecting the removal of pending transactions.||Missing records can reflect operational problems.
732|BTC Classic|Missed bets||The backup watcher omitted the recently added address starting 1diceDCd27. A block reimport was announced.|26 September 2012|The target corresponds to threshold 60000.
752|BTC Classic|Website||A test site adds a live feed.||Interface change.
778|BTC Classic|Network fees|Base fee paid by service 0.0005 BTC|Base fee raised to 0.001 BTC and incoming transaction screening restored.|25 October 2012|The developer corrected the description in post 791. Do not change the player deduction on this evidence.
791|BTC Classic|Network fees|0.001 BTC|The developer reports lowering the fee to 0.0005 BTC again.|29 October 2012|The developer also corrected the alternatives for accepting incoming transactions.
804|BTC Classic|Clients||The operator announces desktop and mobile clients.||The betting mechanism remains address based.
836|BTC Classic|Outage||A full filesystem interrupted processing.||Operational delay.
838|BTC Classic|Payment recipient||Freshly mined coins required manual entry of return addresses in a reported case.||Exception to automatic recipient selection.
879|BTC Classic|Minimum stake|0.001 BTC|A player reports a 0.01 BTC minimum.|By 2 December 2012|Corroborated by posts 886, 887 and 1190.
886|BTC Classic|Minimum stake|0.001 BTC|0.01 BTC|Discussed 3 December 2012|The author wrote max in this message. The follow-up explicitly identifies the minimum.
887|BTC Classic|Minimum stake||The author clarifies that the minimum was raised.||Read with the preceding message.
894|BTC Classic|Processing delays||The developer describes front-end and processing problems.||No new odds.
897|BTC Classic|Funding payments||The service prefers confirmed funds for returns.||Distinguish a delay in paying from the result.
940|BTC Classic|Confirmation policy|Some zero-confirmation payments accepted|Temporarily accept confirmed payments only.|15 December 2012|Revised the same day.
941|BTC Classic|Confirmation policy|Confirmed only|Allow unconfirmed payments with a fee and confirmed inputs.|15 December 2012|See post 943 for the fee.
943|BTC Classic|Confirmation policy||The specified incoming fee is 0.0005 BTC.||No change to the bettor payout implied.
947|BTC Classic|Confirmation policy||Transactions without adequate fees or with unknown unconfirmed ancestors can wait for confirmation.||No fixed delay.
1002|BTC Classic|Roll input|HMAC-SHA512 of transaction ID under the daily secret|HMAC-SHA512 of transaction ID followed by a colon and the output index.|2013-01-03 00:00 GMT|The explicit time applies to the roll calculation. Several outputs can now have distinct rolls.
1032|BTC Classic|Maximum stake|Earlier maximum of up to 250 BTC for some games|The upper ceiling rose to 500 BTC alongside separate rolls for multiple outputs.||This ceiling did not apply to every address.
1189|BTC Classic|Confirmation policy||The operator confirms that some payouts wait for confirmation and withholds the full criteria.||Earlier public conditions cannot determine every later processing time.
1190|BTC Classic|Minimum stake|Outdated website text|The operator confirms a 0.01 BTC minimum.|12 February 2013|Confirmation of an earlier change.
1299|BTC Classic|Bitcoin fork||Processing paused during the temporary Bitcoin chain split.|12 March 2013|This predates Bitcoin Cash.
1301|BTC Classic|Bitcoin fork|Paused|Processing resumed and queued bets would be settled.|12 March 2013|Do not infer a void bet from this interruption.
1315|BTC Classic|Maintenance||A server migration interrupts processing.||Public site access and betting status may differ.
1324|BTC Classic|Maintenance|Paused|Processing resumes with a backlog.||Further interruption in post 1328.
1328|BTC Classic|Maintenance||Another migration interrupts processing.||No rate change specified.
)MAP"
R"MAP(
1398|BTC Classic|Payment deduction|Posted charge 0.0005 BTC|A player received 0.01957 BTC on a 0.01 BTC win with no apparent deduction.|Reported 4 April 2013|This amount is also observed from March in the ledger. A player report cannot establish the activation time.
1515|BTC Classic|Upgrade||The founder reports an upgrade with queued bets.|8 May 2013|5430-satoshi payments appear on this date. The post states no minimum and does not establish causation.
1522|BTC service|Public communications||SatoshiDICE_PR takes on support and mentions both the forum and Reddit.||Useful for identifying the communication channels.
1550|BTC service|Website access||US IP addresses to be blocked from the website.|16 May 2013 as specified in the text|Website access and acceptance of a payment are distinct.
1639|BTC service|Website access||The founder reports an update to the IP location database.||No basis to assign a bettor location from a chain record.
1653|BTC Classic|Website outage||Processing continues during disruption to the website.||Website availability alone is a poor proxy for settlement.
1659|BTC Classic|Secrets||The operator supplies the secrets for 10 through 18 September after website disruption.||No assumption of complete coverage elsewhere.
1662|BTC Classic|Website recovery||The service reports restored operation.||Follows posts 1653 and 1659.
1665|BTC Classic|Server migration||The operator says queued bets will be processed after the upgrade.||Potential lag between payment and response.
1676|BTC Classic|Server migration|Paused|The service reports resumed processing after relocating the database.||Backlog being processed.
1701|BTC Classic|Minimum stake||The service confirms 0.01 BTC and separately mentions possible lower limits for Tribute.||Tribute is a different product.
1715|BTC Classic|Delays||Provider problems affect processing.||No rule change specified.
1731|BTC Classic|Delays||Stalled servers prevent processing.||Followed by recovery updates.
1736|BTC Classic|Below minimum||Below-minimum payments are processed in batches.||A delayed return can be a refund.
1738|BTC Classic|Delays||The operator reports intermittent processing.||No rule change specified.
1741|BTC Classic|Recovery||The operator reports normal processing restored.||No rule change specified.
1743|BTC Classic|Below minimum||The service discusses an unusually delayed batch return.||The delay does not supply a universal time limit.
1755|BTC Classic|Below minimum||Full refunds are automatically sent in batches.|Confirmed 5 March 2014|A single settlement can refund several payments.
1778|BTC Classic|Maximum stake||The maximum still fluctuates.||A historical snapshot cannot fix all maxima.
1784|BTC Classic|Payment deduction|0.0005 BTC according to the operator|0.0001 BTC|Announced 24 May 2014 and subsequently edited|Matching 10000-satoshi deductions are visible on 10 May. There is also evidence of an intervening period without a deduction.
1795|BTC Classic|Menu availability||A player reports that very low probability games disappeared from the site.|Reported 24 June 2014|Delisting alone cannot date the end of settlement at an address.
1822|BTC Classic|Recovery||The service says a temporary server problem was corrected and bets were processed.||No new payout terms.
1843|BTC session|Preview||The service previews a session-based game with internal bets.||Announcement of a future product.
1868|BTC session|Launch plan||The operator expects to launch the new game within one to two weeks.||See the actual release in post 1884.
1876|BTC service|Planned limits||Larger limits and an off-chain product were proposed.||The proposed limits are not treated as deployed.
1884|BTC session|Launch||The operator releases the session-based game.|5 November 2014|Classic and session wagering overlapped. This notice does not terminate Classic.
2015|BTC session|Withdrawals||The operator requires at least one confirmed deposit before withdrawals.||On-chain deposits and withdrawals do not identify individual rounds.
2058|BTC session|Statistics||The off-chain 24-hour bet variables were removed temporarily from global statistics.||Scope of API data changed.
2100|BTC Classic|Outage||On-chain betting is down and bets are queued.|16 January 2015|Not a permanent closure notice.
2106|BTC service|Outage||The operator reports further back-end work.||Separate deposits from wagers.
2145|BTC Classic|Multisignature payment||The operator reports a refund after a problem sending to a multisignature address.||Manual intervention is possible.
2222|BTC Classic|Restart||The service reports a database move and activation of the chain game.||A later report still discusses delayed processing.
2227|BTC Classic|Restart||The service describes outstanding bets and continuing installation work.||No definite completion time.
2374|BTC Classic|Delayed settlement||The operator distinguishes delayed play from a separate compensatory credit.||Compensation can be independent of the wager.
2381|BTC Classic|Verification||The operator describes transaction lookup and daily secrets disclosed the next day.||The service also reports a break in publication.
2386|BTC Classic|Multisignature payment||The operator reports that multisignature payments remain unsupported.||An unprocessed payment need not be a loss.
2422|BTC Classic|Multisignature payment||A further manual refund is confirmed.||The operator reiterates that multisignature bets are unsupported.
2426|BTC Classic|Payment recipient||The service recommends wallets controlled by the bettor and warns against exchange withdrawals.||Attribution to the sender can fail for custodial transfers.
2719|BTC session|Withdrawals||Failed withdrawals now leave the internal balance synchronized.||A withdrawal is an account operation.
3096|BTC Classic|Interruption||The operator is rescanning and reindexing to resume processing.||This can delay a payout.
3126|BTC Classic|Delisting|Addresses listed on the website|Classic is deprecated and addresses are no longer listed. The service says it will still process wagers.|Reported 12 November 2015|Processing could continue after delisting.
3554|BTC Classic|Deprecation||The CTO confirms deprecation and discusses a possible relaunch.|23 February 2016|A declaration of deprecation is insufficient to date the last payout.
3876|BTC Classic|Closure statement||The operator says on-chain bets are no longer processed.|9 May 2016|The independent closure audit finds 102 game-like responses among 106 subsequent payments through 4 June.
4119|BTC Classic|Missing settlement||A player reports that the 7 June payment to the 73% game did not play.|Reported 8 June 2016|First payment after the final supported win. The wager output was collected in 2017.
4125|BTC Classic|Disabled||The operator confirms that on-chain bets are disabled until further notice.|9 June 2016|Consistent with the missing response on 7 June. Exact shutdown time remains unknown.
4176|BTC Classic|Possible reimbursement||The operator directs the player to a private message.|16 June 2016|A separate exact-principal transfer was found that day. Its purpose and sender are unverified.
5289|BTC session|House edge|1.9%|Planned reduction to 0.9%.|Scheduled for 28 February 2017 at noon GMT|Applies to the session game.
5292|BTC session|House edge|1.9%|The operator confirms 0.9% and service resumption.|28 February 2017|Classic was already disabled.
5295|BTC session|Withdrawal fees||The operator raises the target transaction fee for withdrawals.||Do not use as a Classic payment deduction.
5302|BTC session|Observability||Deposits and withdrawals are on chain. Individual bets are internal.||This is why the session game cannot enter the wager reconstruction.
5335|BTC service|Ownership||The operator reports new ownership and distances the service from its previous management.|3 September 2017|No exact transfer time provided.
5338|BTC service|Ownership||The spokesperson discusses how control of the domain may have changed.||Presented as the spokesperson's understanding.
5345|BCH|Return to on-chain betting|Session-based service|The operator confirms a return to address-based play on Bitcoin Cash.|Announced 22 September 2017|The first recorded BCH wager predates this post, on 7 September.
5370|BCH|Example payout||The operator reports a win of 0.50687 BCH on 0.0005 BCH.|29 January 2018|The 1013.74x ratio agrees with the original menu. The later 0.01 minimum cannot be backdated.
5374|BCH|Ownership||The operator says ownership changed since 2015.||This does not date the transition to BCH.
5388|BCH|Roll computation||Hash the concatenated seed, transaction ID and four-byte output index with SHA-256, then seed a Mersenne Twister to obtain the roll.|Described 24 February 2018|The operator links verification code and a seed commitment. Distinct from Classic BTC HMAC.
5395|BCH|Interface||The operator reports work on a redesign and mobile site.||Planned change.
5396|BCH|Interface||Chinese, Japanese and Korean versions announced.||No change to game odds established.
5399|BCH|Support||The operator announces a dedicated support team.||Communication channel.
5405|BCH|Interface reversal||A player reports that the 3x and 1.33x options switched.|16 April 2019|See the response and refund in posts 5406 and 5408.
5406|BCH|Interface reversal|3x and 1.33x reversed in the interface|The operator acknowledges the error and offers reimbursement.|16 April 2019|A separate change in thresholds was observed that day. The post only establishes a display issue.
5408|BCH|Individual refund||The player reports receiving a full refund.||A player report of a specific case.
5410|BCH|Bet placement||A bettor sends BCH directly from a wallet without an account.||Individual payments can be observed.
5414|BCH|Custody||The operator distinguishes a custodial service from a bettor-controlled wallet.||Attribution caveat.
5418|BCH|Backend||A performance upgrade is announced.||No change in odds specified.
5419|BCH|Backend||The operator says mobile users also benefit from the upgrade.||No change in odds specified.
5420|BCH|Secret selection||The daily secret is selected at first processing, typically near broadcast but possibly later.|Explained 4 May 2019|The confirmation date is an imperfect proxy for the service date.
5428|BCH|Threshold observation||A player describes a 1000x bet requiring a roll below 65.|25 November 2020|The threshold is consistent with the contemporaneous menu. Other allegations are unverified.
5433|BCH|Verification||A third party publishes a verification tool and links an explanation.||Supporting context only.
5435|BCH|Official discussion||SatoshiDICE_PR moves the discussion to the Bitcoin Cash thread.|21 July 2025|Topic 5551174 continues the history.
B1|BCH promotion|Nine million bets||The operator announces extra payments on selected bets.||Read the edit time. The promotion is separate from the regular payout schedule.
B2|BCH promotion|Award 1||The operator reports crossing nine million wagers and names the first award.||A separate promotional transfer can share the bettor address.
B3|BCH promotion|Award 2||A 3x winning wager receives an extra award.||Additional transfer.
B4|BCH promotion|Award 3||A 1.5x winning wager receives an extra award.||Additional transfer.
B5|BCH promotion|Award 4||A losing 10x wager is selected for an additional payment.||Receiving this payment does not turn the roll into a win.
B6|BCH promotion|Award 5||A second losing 10x wager is selected.||Additional transfer.
B7|BCH promotion|Award 6||A 10x winning wager receives a 0.02 BCH award.||Additional transfer.
B8|BCH promotion|Award 7||A 3x winning wager receives a 0.02 BCH award.||Additional transfer.
B9|BCH promotion|Award 8||A 2x winning wager receives a 0.02 BCH award.||Additional transfer.
B10|BCH promotion|Awards 9 to 11||The operator reports three further 0.02 BCH awards.||Additional transfers.
B11|BCH promotion|October campaign||The operator announces a further week of awards.||See the terms in the next message.
B12|BCH promotion|October campaign||Fifty awards worth USD 5 in BCH are advertised for entrants regardless of the underlying result.|8 October 2025|Prizes go to betting addresses and are separate from regular winnings.
)MAP";
