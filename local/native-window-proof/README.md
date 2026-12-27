# Linux exact window refusal

Run `sh local/native-window-proof/run.sh` from the driver root with Docker.
The image build installs Debian packages. Tests run as an unprivileged user
with networking disconnected, no host volumes and fresh Xvfb and D-Bus
sessions. The new probes send no action requests. The last stage runs the
existing cooperating fixture suite, including its isolated semantic presses.
A GAP line records a limitation of that fixture. It is not a positive proof.

## Observations on 7f13555

Debian bookworm arm64, GTK 3.24.38, Zenity 3.44.0, AT-SPI 2.46.0,
Xvfb 21.1.7. See results.txt for the property inventory and checks.

* Stock Zenity had one visible XID and one accessible dialog. Two plain
  GtkWindows had two XIDs and two distinct accessible object paths under
  one unique bus owner. Both twins had the same title and accessible name,
  identical attributes and empty AccessibleId. XRes local client credentials
  and the accessibility bus daemon's owner credentials agreed with the
  launched process in both cases. Those checks audit process identity only.
  The probe never pairs by PID, title, ordering, geometry or cardinality.
* We found no authenticated XID to accessible path association in these
  exposed properties. A client can also set its own X properties. An object
  path belongs to a particular provider connection and can outlive a
  widget mapping or be reused. Even a lone candidate lacks positive proof.
  All three requests to the general adapter returned MD_UNSUPPORTED and
  exposed no tree. Keep command 8 disabled. This says nothing about
  other toolkits, compositors or future trusted brokers.
* The cooperating fixture uses a private parent association. Swapped names
  refused. Persistent marker deletion during the final button lookup was
  stale with zero clicks. Deletion after dispatch was unknown with one click,
  never replayed. Same-process replacement lost access.
* A separate negative control removed the marker, read back absence and
  restored the same value between tree calls. The fixture returned data
  because same_lifetime samples current bytes and StructureNotify does not
  cover property changes. A second connection subscribed before binding
  saw PropertyDelete and PropertyNewValue in order despite identical final
  bytes. No action was attempted. This is a fixture limitation only.

## Conditions for reconsidering refusal

A trusted authority would have to bind approval to the exact server and
window incarnation, process birth, accessibility bus and unique owner,
object path and provider object lifetime. Start observing before accepting
the binding. Invalidate permanently on destruction, marker mutation,
owner loss, replacement, revocation, ambiguity or a monitoring gap.
Re-read and fence outstanding events on the watched connection after the
last semantic lookup, verify the authority and cancellation again immediately
before dispatch, then verify the postcondition under the same identity.
A subscription cannot authenticate a mapping or close the race between
two independent servers and an input call. Without a trusted dispatch
boundary refuse. Loss of certainty after sending remains unknown.

This is a correctness experiment. It measures no comparative performance.
