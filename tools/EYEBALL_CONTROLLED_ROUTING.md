# Eyeball controlled routing

This is a Windows owner experiment with live inference. The service default remains unchanged.
The desktop broker uses the same Credential Manager implementation as the relay, under a separate target.
Never place the hosted credential in relay messages, command-line arguments, build settings or source.
The OpenAI project and signed-off credit snapshot are enrolled on the owner machine only.

## Safety boundary

* In the local website preview, select eyeball_controlled in OES_CHAT_PROVIDER. Use an isolated Ollama process on loopback 11435. The production worker keeps its original 11434 streaming path.
* Run python -m oes_core_launcher.intelligence from the candidate for the native panel. Test connection reads model metadata. Connect and Reconnect verify before enabling. Disconnect blocks new calls. A request already sent can incur cost.
* Only an exact approved standalone public topic can enter the hosted preview. The provider reconstructs the prompt from constants. Arbitrary text, browser context and prior turns never leave through that route. Direct qualification is for operator-supplied non-personal questions only.
* The live worker needs explicit one-time arm_canary enrollment on the provisioned owner database. Only four fixed science topics are eligible for one hour and up to four attempts in total. No tools, no stored responses, no forwarding visitor transcripts. Website policy retains final authority. Production always retains local inference for other topics and pre-delivery failures. This is not a cloud failover service if the Windows worker is offline.
* Select Ollama or disconnect OpenAI to stop hosted dispatch immediately. A worker restart cannot replenish any allowance. Keep the previous worker source for rollback and use the established launcher restart. The AWS image and lease protocol do not change.

## Credit accounting

The local SQLite transaction reserves each attempt at worst-case uncached text pricing including a framing allowance. All reservations persist, including failures. Reject pending concurrent calls, duplicate hosted turns, stale credit verification, a clock before verification, a one-hour expiry buffer, or insufficient credit above a $1 cushion. At most 32 hosted attempts and $0.10 reserved per enrollment. Any incomplete or unaccounted hosted attempt disables the connection. Reconnect does not reset caps. The first limit wins.

Reconcile completed input, cached input and output against the project-filtered OpenAI dashboard. The estimated balance only reflects this broker. Billing can lag and other clients can consume credits. Do not renew approval by deleting the database or automate resets. No general rollout until account-wide accounting and worker-offline behavior are qualified. Prices must be rechecked before extending the window.

Metrics exclude request text and replies. The live worker stores timing and usage only for local completions, retaining the last 500. First content, service release and browser display measure different boundaries. A missing metric stays blank.
