# suitenumerique\.st Release Notes

**Topics**

- <a href="#v0-9-0">v0\.9\.0</a>
    - <a href="#release-summary">Release Summary</a>
    - <a href="#minor-changes">Minor Changes</a>
    - <a href="#breaking-changes">Breaking Changes</a>
    - <a href="#security-fixes">Security Fixes</a>
    - <a href="#bugfixes">Bugfixes</a>
    - <a href="#new-plugins">New Plugins</a>
        - <a href="#lookup">Lookup</a>
    - <a href="#new-modules">New Modules</a>
- <a href="#v0-8-2">v0\.8\.2</a>
    - <a href="#minor-changes-1">Minor Changes</a>
    - <a href="#security-fixes-1">Security Fixes</a>
    - <a href="#bugfixes-1">Bugfixes</a>
- <a href="#v0-8-1">v0\.8\.1</a>
    - <a href="#minor-changes-2">Minor Changes</a>
    - <a href="#breaking-changes-1">Breaking Changes</a>
    - <a href="#bugfixes-2">Bugfixes</a>
- <a href="#v0-8-0">v0\.8\.0</a>
    - <a href="#release-summary-1">Release Summary</a>
    - <a href="#minor-changes-3">Minor Changes</a>
    - <a href="#breaking-changes-2">Breaking Changes</a>
    - <a href="#bugfixes-3">Bugfixes</a>
- <a href="#v0-7-2">v0\.7\.2</a>
    - <a href="#breaking-changes-3">Breaking Changes</a>
- <a href="#v0-7-1">v0\.7\.1</a>
    - <a href="#minor-changes-4">Minor Changes</a>
    - <a href="#breaking-changes-4">Breaking Changes</a>
    - <a href="#bugfixes-4">Bugfixes</a>
- <a href="#v0-7-0">v0\.7\.0</a>
    - <a href="#release-summary-2">Release Summary</a>
    - <a href="#minor-changes-5">Minor Changes</a>
    - <a href="#breaking-changes-5">Breaking Changes</a>
    - <a href="#security-fixes-2">Security Fixes</a>
- <a href="#v0-6-0">v0\.6\.0</a>
    - <a href="#release-summary-3">Release Summary</a>
    - <a href="#minor-changes-6">Minor Changes</a>
- <a href="#v0-5-1">v0\.5\.1</a>
    - <a href="#minor-changes-7">Minor Changes</a>
    - <a href="#bugfixes-5">Bugfixes</a>
- <a href="#v0-5-0">v0\.5\.0</a>
    - <a href="#release-summary-4">Release Summary</a>
    - <a href="#minor-changes-8">Minor Changes</a>
    - <a href="#breaking-changes-6">Breaking Changes</a>
    - <a href="#deprecated-features">Deprecated Features</a>
- <a href="#v0-4-0">v0\.4\.0</a>
    - <a href="#release-summary-5">Release Summary</a>
    - <a href="#minor-changes-9">Minor Changes</a>
    - <a href="#bugfixes-6">Bugfixes</a>
- <a href="#v0-3-1">v0\.3\.1</a>
    - <a href="#minor-changes-10">Minor Changes</a>
- <a href="#v0-3-0">v0\.3\.0</a>
    - <a href="#release-summary-6">Release Summary</a>
    - <a href="#minor-changes-11">Minor Changes</a>
    - <a href="#bugfixes-7">Bugfixes</a>
    - <a href="#new-plugins-1">New Plugins</a>
        - <a href="#callback">Callback</a>
- <a href="#v0-2-2">v0\.2\.2</a>
    - <a href="#minor-changes-12">Minor Changes</a>
    - <a href="#bugfixes-8">Bugfixes</a>
- <a href="#v0-2-1">v0\.2\.1</a>
    - <a href="#minor-changes-13">Minor Changes</a>
- <a href="#v0-2-0">v0\.2\.0</a>
    - <a href="#release-summary-7">Release Summary</a>
    - <a href="#minor-changes-14">Minor Changes</a>
    - <a href="#bugfixes-9">Bugfixes</a>
- <a href="#v0-1-1">v0\.1\.1</a>
    - <a href="#minor-changes-15">Minor Changes</a>
    - <a href="#bugfixes-10">Bugfixes</a>
- <a href="#v0-1-0">v0\.1\.0</a>
    - <a href="#release-summary-8">Release Summary</a>
    - <a href="#major-changes">Major Changes</a>
    - <a href="#minor-changes-16">Minor Changes</a>

<a id="v0-9-0"></a>
## v0\.9\.0

<a id="release-summary"></a>
### Release Summary

Remove all dependencies to Ansible Galaxy following the compromission\.
Added the PostgreSQL role\, bumped dependencies and some minor fixes\.

<a id="minor-changes"></a>
### Minor Changes

* Update dependency pyyaml to v6\.0\.5
* Update dependency suitenumerique/conversations to v0\.0\.32\. The conversations workers now also re\-index the conversations and build the presentations\. Deploy the workers if you did not do it\. The backend now refuses a logout with the GET method\. Deploy the frontend and the backend with the same tag\, because the v0\.0\.31 frontend uses GET\.
* Update dependency suitenumerique/drive to v1\.4\.0\. A Celery worker now sends the invitation emails\. Deploy the drive workers\. If you set <code>st\_drive\_workers\_env</code> separately\, add the <code>DJANGO\_EMAIL\_\*</code> variables to it\. The upgrade invalidates the open Collabora sessions\. Ask the users to save and close their documents before the deploy\. The default theme is now a neutral gray\. Set <code>FRONTEND\_THEME\=dsfr\-light</code> to keep the previous theme\.
* Update dependency suitenumerique/meet to v1\.42\.0
* Update dependency suitenumerique/transfers to v0\.7\.0\. Only the owner of a deposit space can now deactivate its deposits\.
* Update dependency typer to v0\.30\.2
* Update docker\.io/collabora/code Docker tag to v26\.04\.7\.1\.1
* Update docker\.io/livekit/egress Docker tag to v1\.16\.0\. The MP4 recordings now use the requested audio bitrate\, so their size can change\.
* Update docker\.io/livekit/livekit\-server Docker tag to v1\.14\.1
* Update docker\.io/rspamd/rspamd Docker tag to v4\.3\.3\. rspamd 4\.3\.3 gives the <code>soft reject</code> action to a message that hung workers two times in one hour\, for one day\. Every 10 minutes\, rspamd lets one scan of this message through\, and a completed scan removes the block\. The messages backend holds such a message and tries it again\. Set <code>hang\_blacklist\_strikes \= 0</code> in <code>local\.d/options\.inc</code> to get the behavior of 4\.3\.2\.
* Update docker\.io/rspamd/rspamd Docker tag to v4\.3\.5\. rspamd reads more MIME parts and adds the symbol <code>CHARSET\_HIDDEN\_URL</code> with a score of 4\, which is equal to the default <code>st\_messages\_mpa\_rspamd\_add\_header\_score</code>\. Browser pages of other sites can no longer use the controller without a password\.
* Update ghcr\.io/google/cadvisor Docker tag to v0\.62\.0
* conversations \- the Caddyfile of the role now serves the attachments and the generated presentations on <code>/media/\*</code> from S3\. The presentations need this path since v0\.0\.32\. Run <code>st\-cli bootstrap conversations \<env\></code>\, or add <code>CADDY\_S3\_PROTOCOL</code>\, <code>CADDY\_S3\_HOST</code> and <code>CADDY\_S3\_BUCKET</code> to <code>st\_conversations\_caddy\_env</code> and <code>MEDIA\_BASE\_URL</code> to <code>st\_conversations\_backend\_env</code>\.
* postgresql\: added the <code>postgresql</code> role\. It installs PostgreSQL from the PGDG apt repository\, as a standalone server or as a repmgr cluster\, and it can manage pgbackrest backups\. The role uses the new <code>suitenumerique\.st\.postgresql\_user</code>\, <code>postgresql\_db</code>\, <code>postgresql\_ext</code>\, <code>postgresql\_privs</code>\, and <code>postgresql\_pg\_hba</code> modules\, so it needs no Galaxy collection\. The collection also adds the <code>postgresql\_membership</code> module\, which grants role memberships\, for example <code>pg\_monitor</code>\.

<a id="breaking-changes"></a>
### Breaking Changes

* The <code>suitenumerique\.st\.hashi\_vault</code> lookup verifies the server with the CA certificates of the operating system\, not with <code>certifi</code>\. Keep them up to date on a host that runs st\-cli from <code>pipx</code>\. The lookup does not read <code>VAULT\_SKIP\_VERIFY</code> and <code>REQUESTS\_CA\_BUNDLE</code>\. Use <code>ansible\_hashi\_vault\_validate\_certs</code>\, and <code>ansible\_hashi\_vault\_ca\_cert</code> or <code>VAULT\_CACERT</code>\.
* The collection has no dependencies\, so an install does not contact <code>galaxy\.ansible\.com</code>\. It no longer needs <code>ansible\.posix</code> and <code>containers\.podman</code>\. The <code>podman</code> role sets <code>net\.ipv4\.ip\_unprivileged\_port\_start</code> with <code>ansible\.builtin</code> tasks\, and logs in to the registries with the new <code>suitenumerique\.st\.podman\_login</code> module\.
* meet \- meet v1\.42\.0 requires PostgreSQL 15 or later\. Upgrade the database before you deploy this release\. With PostgreSQL 14\, the migration fails and the new backend cannot use the database\.
* st\-cli\: <code>st\-cli deploy</code> and <code>st\-cli reset</code> refuse a <code>versions\.collection</code> release before 0\.9\.0\, because that release needs collections from Galaxy\, which st\-cli no longer installs\. Run <code>st\-cli upgrade</code>\. A branch or a commit in <code>versions\.collection</code> is still valid\.
* st\-cli\: the <code>hashi\_vault</code> secret backend uses the new <code>suitenumerique\.st\.hashi\_vault</code> lookup\, and st\-cli no longer installs <code>community\.hashi\_vault</code>\. Run <code>st\-cli upgrade</code>\: it replaces the old lookup name in the committed files\, and lists the files and the options to change by hand\. Commit the changes\. <code>st\-cli deploy</code> and <code>st\-cli reset</code> refuse a tree that still contains the old name\.
* st\-cli\: the <code>hashivault</code> extra is removed\, and the <code>full</code> extra no longer installs <code>hvac</code> and <code>certifi</code>\. The lookup supports only the <code>token</code> auth method\. It reads the token\, the token file and the CA bundle from the same variables and environment variables as the old lookup\. The default token file is <code>\~/\.vault\-token</code>\. It sends the namespace of <code>VAULT\_NAMESPACE</code> or <code>ansible\_hashi\_vault\_namespace</code>\. A term is <code>path\[\:field\]</code>\, with an optional <code>secret\=</code> prefix\. The lookup refuses the other options in the term\, and the keywords that it does not know\, such as <code>return\_format</code>\. It follows a redirect of a standby node only from HTTPS to HTTPS\, to the same path\. It refuses a server URL without <code>http\://</code> or <code>https\://</code>\, and a token or a namespace with a space or a line break\.

<a id="security-fixes"></a>
### Security Fixes

* A deployment no longer downloads collections from <code>galaxy\.ansible\.com</code>\, which was compromised in December 2026\.
* The <code>suitenumerique\.st\.podman\_login</code> module sends the registry password on the standard input\. <code>containers\.podman\.podman\_login</code> put it in the process arguments\, where other users of the host could see it\.
* docs\, drive\, meet \- Caddy no longer sends the session cookie of the user to the S3 server on <code>/media/\*</code>\. The role applies this change at the next deployment\. You do not need a new variable\.

<a id="bugfixes"></a>
### Bugfixes

* st\-cli\: <code>st\-cli reset</code> installs the collection before it removes the unit\. Before\, a <code>versions\.collection</code> that does not exist removed the unit\, and the deploy then failed\.

<a id="new-plugins"></a>
### New Plugins

<a id="lookup"></a>
#### Lookup

* suitenumerique\.st\.hashi\_vault \- Read a secret from OpenBao or HashiCorp Vault with a token\.

<a id="new-modules"></a>
### New Modules

* suitenumerique\.st\.podman\_login \- Log in to a container registry with podman\.
* suitenumerique\.st\.postgresql\_db \- Create a PostgreSQL database\.
* suitenumerique\.st\.postgresql\_ext \- Create a PostgreSQL extension\.
* suitenumerique\.st\.postgresql\_membership \- Grant PostgreSQL group roles to roles\.
* suitenumerique\.st\.postgresql\_pg\_hba \- Make a rule present in a pg\_hba\.conf file\.
* suitenumerique\.st\.postgresql\_privs \- Grant table privileges to a PostgreSQL role\.
* suitenumerique\.st\.postgresql\_user \- Create or update a PostgreSQL role\.

<a id="v0-8-2"></a>
## v0\.8\.2

<a id="minor-changes-1"></a>
### Minor Changes

* Update dependency cryptography to v51\.0\.1
* Update dependency suitenumerique/transfers to v0\.6\.1\. The deploy applies the migration <code>0014\_deposits</code>\, which only adds tables\, an index and a constraint\. The new deposit and inbox settings are optional\. The image includes the Drive origin fix for the frontend CSP\. If <code>TRANSFERS\_FRONTEND\_S3\_ORIGIN</code> carries the Drive origin as a workaround\, remove it from <code>st\_transfers\_frontend\_env</code>\.
* Update docker\.io/livekit/livekit\-server Docker tag to v1\.14\.0\. The configuration of the role and meet v1\.39\.0 need no change\. Read the upgrade notes of livekit v1\.14\.0 if you use your own tokens\, agents or integrations with the livekit server\.
* Update docker\.io/rspamd/rspamd Docker tag to v4\.3\.2\. The main process of rspamd 4\.3\.2 stops and starts again a worker that sends no heartbeat for about 4 minutes\. Set <code>heartbeats\_loss\_max \= 0</code> in <code>local\.d/options\.inc</code> to get the behavior of 4\.3\.1\.
* Update docker\.io/valkey/valkey Docker tag to v9\.2\.2
* Update ghcr\.io/docspecio/api Docker tag to v3\.0\.2

<a id="security-fixes-1"></a>
### Security Fixes

* st\-cli \- <code>st\-cli bootstrap</code> writes the <code>\.gitignore</code> entries for <code>\.vault\-pass</code> and <code>ssh/config\.local</code>\. Before\, only the first <code>st\-cli deploy</code> wrote them\, so a commit made right after a bootstrap would include the vault password\.

<a id="bugfixes-1"></a>
### Bugfixes

* contacts \- pull the public images from <code>ghcr\.io/suiteterritoriale</code>\. The <code>ghcr\.io/suitenumerique/contacts\-\*</code> images are private\, so a deploy without a <code>read\:packages</code> token in <code>st\_contacts\_registries</code> failed on the image pull\. Contacts is now public as <code>suiteterritoriale/contacts</code> and publishes public images there\.
* messages \- remove the <code>URLHAUS\_ABUSE\_CH</code> and <code>BAZAAR\_ABUSE\_CH</code> rules from the rspamd <code>multimap</code> configuration\. Since 21 October 2026\, abuse\.ch answers <code>410 Gone</code> on the URLs of these rules\. Its exports need an Auth\-Key\, so rspamd cannot load the two maps\. To use the feeds again\, copy <code>roles/messages/templates/mpa/rspamd/multimap\.conf\.j2</code> to your own template and add the rules with your Auth\-Key\. Then set this template for <code>rspamd\_config/local\.d/multimap\.conf</code> in <code>st\_messages\_mpa\_rspamd\_config\_templates</code>\.
* st\-cli \- <code>st\-cli oneoff</code> keeps the line breaks of a multi\-line command\, for example <code>python manage\.py shell \-c \"\.\.\.\"</code>\. Before\, <code>sudo \-i</code> changed each line break into a line continuation\, and the remote shell joined the lines into one line\.

<a id="v0-8-1"></a>
## v0\.8\.1

<a id="minor-changes-2"></a>
### Minor Changes

* Update dependency ansible\-core to v2\.22\.1
* Update dependency cryptography to v51
* Update dependency molecule to v26\.12\.0
* Update dependency suitenumerique/conversations to v0\.0\.31
* Update dependency suitenumerique/meet to v1\.39\.0
* Update docker\.io/collabora/code Docker tag to v26\.04\.6\.2\.1
* Update docker\.io/valkey/valkey Docker tag to v9\.2\.1
* Update ghcr\.io/google/cadvisor Docker tag to v0\.61\.1
* Update ghcr\.io/sylvinus/exav Docker tag to v0\.0\.3

<a id="breaking-changes-1"></a>
### Breaking Changes

* conversations\: the migrations of conversations 0\.0\.30 and 0\.0\.31 remove the <code>ui\_messages</code> column of the conversations\. They also change the ASCII letters of the stored user emails to lowercase and remove the spaces around them\. A backward migration does not restore the data\, and the 0\.0\.29 backend does not start on the migrated database\. Make a database backup before the deploy\. A rollback to 0\.0\.29 needs this backup\.
* meet\: meet 1\.38\.0 refuses the login of a new OIDC <code>sub</code> whose email already belongs to another user\, unless <code>OIDC\_FALLBACK\_TO\_EMAIL\_FOR\_IDENTIFICATION</code> is on\. Set <code>OIDC\_ALLOW\_DUPLICATE\_EMAILS\=True</code> in <code>st\_meet\_backend\_env</code> to permit it\. Do not set the two variables to <code>True</code> together\, because the backend then stops at startup\. The migrations normalize the stored user emails\: ASCII letters become lowercase\, spaces go\, and a blank email becomes NULL\. Room tokens now come from <code>POST /api/v1\.0/rooms/\{id\}/join/</code>\, which needs a CSRF token for session callers\. Update API clients that read the <code>livekit</code> block of the <code>GET</code> response\. An unregistered room with a UUID as name now returns 404\.
* messages\: exav 0\.0\.3 reads database format 5 only\. If <code>st\_messages\_mpa\_antivirus\_engine</code> is <code>exav</code>\, rebuild the <code>\.exavdb</code> file of <code>st\_messages\_mpa\_exav\_db\_url</code> with exav 0\.0\.3 before the deploy\. exav 0\.0\.3 also stops at startup if <code>st\_messages\_mpa\_exav\_env</code> sets one of the seven removed <code>EXAV\_ICAP\_\*</code> variables\. Remove these lines\.

<a id="bugfixes-2"></a>
### Bugfixes

* conversations\: mount the <code>st\_conversations\_llm\_configuration\_src</code> catalog in the worker container too\. The worker reads the same catalog as the backend\.

<a id="v0-8-0"></a>
## v0\.8\.0

<a id="release-summary-1"></a>
### Release Summary

Added the contacts role and st\-cli setup\, Drive updated to v1\,
added oneoff \-\-image and oneoff \-\-timeout parameters on st\-cli\,
multiple upgrades\, and multiple fixes\.

<a id="minor-changes-3"></a>
### Minor Changes

* Update clamav/clamav Docker tag to v1\.5\.5
* Update dependency certifi to \>\=2026\.11\.20
* Update dependency molecule to v26\.11\.1
* Update dependency restic/restic to v0\.20\.0
* Update dependency suitenumerique/conversations to v0\.0\.29
* Update dependency suitenumerique/drive to v1\.1\.1
* Update dependency suitenumerique/meet to v1\.37\.0
* Update dependency suitenumerique/transfers to v0\.5\.3
* Update dependency typer to v0\.29\.3
* Update docker\.io/clamav/clamav Docker tag to v1\.5\.5
* Update docker\.io/collabora/code Docker tag to v26\.04\.6\.1\.1
* Update docker\.io/rspamd/rspamd Docker tag to v4\.3\.1
* Update docker/login\-action digest to 8aa5831
* cli\: add <code>contacts</code> app support to bootstrap\: no S3 or SMTP prompts\, a generated <code>SALT\_KEY</code>\, <code>DRAMATIQ\_BROKER\_URL</code> and <code>DRAMATIQ\_RESULT\_BACKEND\_URL</code> derived from <code>REDIS\_URL</code>\, and the frontend env with <code>CONTACTS\_FRONTEND\_BACKEND\_SERVER</code>\.
* contacts\: add a <code>contacts</code> role that deploys the Contacts application \(suitenumerique/contacts\) as a frontend \(Caddy\) \+ backend core with a Dramatiq workers sub\-app on the rootless podman base\. The images default to the upstream <code>main</code> tag\, because Contacts has no release yet\.
* docs\: add a <code>file\-scanner\.config\.alloy\.j2</code> monitoring example that scrapes the API and worker metrics endpoints on each host\, with <code>vault\_prometheus\_api\_key</code> as the bearer token\, and ships the <code>file\-scanner</code> user\'s journal to Loki\.
* drive \- the Caddy media proxy now sets <code>Content\-Security\-Policy\: default\-src \'none\'\; sandbox</code> and <code>X\-Content\-Type\-Options\: nosniff</code> on the media responses\. It also relays the <code>Content\-Disposition</code> of the media\-auth response on <code>/media/preview/</code>\. Drive 1\.0\.1 expects these headers\.
* file\_scanner\: bump exav to 0\.0\.3 and size it from the host\. <code>EXAV\_WORKERS</code> defaults to the application worker\'s concurrency \(<code>st\_file\_scanner\_exav\_workers</code>\) instead of one per CPU core\, and exav spills to a host directory\, <code>exav\_spill/</code> under the application directory\, instead of the container layer\. <code>EXAV\_LISTEN\_HEALTH</code> gives the image\'s <code>/exav \-\-ping</code> a listener of its own\, so busy scan workers no longer make the container unhealthy\.
* file\_scanner\: bump file\-scanner to 0\.6\.0\. <code>st\_file\_scanner\_worker\_scan\_time\_limit</code> \(default 600\) sets the worker\'s <code>WORKER\_SCAN\_TIME\_LIMIT</code>\, the wall\-clock limit on one scan job\, download included\. A job past it is reported as a <code>scan\_time\_limit</code> error instead of being retried twice and dropped with no verdict\.
* file\_scanner\: clamav can be turned off to scan with exav alone\. <code>st\_file\_scanner\_clamav\_enabled</code> \(default <code>true</code>\) joins <code>st\_file\_scanner\_exav\_enabled</code>\, and at least one must be enabled\. The role now wires the application to the engines it deploys\: <code>CLAMAV\_HOSTS</code>\, <code>EXAV\_HOSTS</code> and <code>DEFAULT\_SCANNERS</code> are set in the compose <code>environment</code> of the API and the worker\, <code>DEFAULT\_SCANNERS</code> naming every enabled engine unless <code>st\_file\_scanner\_default\_scanners</code> overrides it\. The API and the worker wait for every enabled engine to be healthy\.
* file\_scanner\: the default scan limits fit the job budget\. <code>EXAV\_MAX\_SCAN\_SECS</code> and clamd\'s <code>MaxScanTime</code> go from 900 s to 270 s\, below the 300 s socket timeout\, so a long scan comes back partial\. The docs give the budget and how to raise it for larger files\, with <code>EXAV\_TIMEOUT</code> for exav\.
* st\-cli \- <code>st\-cli bootstrap transfers</code> writes <code>TRANSFERS\_FRONTEND\_DRIVE\_ORIGIN</code> in the frontend env\, derived from <code>DRIVE\_BASE\_URL</code>\, so the frontend Caddy CSP allows the Drive origin in <code>connect\-src</code>\. The transfers images released before the upstream <code>fix/drive\-csp\-origin</code> fix ignore it\, see the \"Drive integration\" section of <code>docs/07\-transfers/01\-transfers\.md</code>\.
* st\-cli\: the file\-scanner env blob no longer carries <code>CLAMAV\_HOSTS</code>\, which the role now sets itself\.

<a id="breaking-changes-2"></a>
### Breaking Changes

* drive \- drive 1\.1\.1 changes the backend env\. <code>RESTRICT\_UPLOAD\_FILE\_TYPE</code> takes <code>allowlist</code>\, <code>denylist</code> or <code>off</code> instead of <code>True</code> or <code>False</code>\. <code>DJANGO\_FILE\_MIMETYPE\_ALLOWED</code> becomes <code>FILE\_MIMETYPE\_ALLOWED</code>\. <code>DJANGO\_EMAIL\_APP\_NAME</code> sets the product name in the emails and defaults to <code>Drive</code>\. The French emails used <code>Fichiers</code> before\. Drive also removes the <code>drive\_storage\_used\_bytes</code> metric and the item counts of the business metrics\. Update the overrides in <code>st\_drive\_backend\_env</code>\, the dashboards and the alerts\, see the \"Upgrading to drive v1\" section of <code>docs/01\-drive/01\-drive\.md</code>\.
* file\_scanner\: a <code>DEFAULT\_SCANNERS</code>\, <code>CLAMAV\_HOSTS</code> or <code>EXAV\_HOSTS</code> line in <code>st\_file\_scanner\_env</code> is now overridden by the role\. With exav enabled\, <code>DEFAULT\_SCANNERS</code> names it by default\: set <code>st\_file\_scanner\_default\_scanners</code> to keep exav deployed but unused\.
* file\_scanner\: exav needs <code>st\_file\_scanner\_exav\_db\_url</code>\. An <code>EXAV\_DB\_URL</code> line in <code>st\_file\_scanner\_exav\_env</code> is overridden by it\, and the deploy fails while it is empty\. Move the URL to the new variable\. exav 0\.0\.3 reads database format 5 only\: rebuild the <code>\.exavdb</code> with exav 0\.0\.3 before deploying\.
* file\_scanner\: exav no longer compiles clamav\'s signatures\. The <code>clamav\_data</code> volume is no longer mounted into exav\, so <code>EXAV\_SIG\_DIR\=/var/lib/clamav</code> stops working\; use a prebuilt database\.

<a id="bugfixes-3"></a>
### Bugfixes

* podman \- a deployment now fails when the application unit is not <code>active</code> at the end\, and restarts a unit that is not <code>active</code> even when nothing changed\. A replay after a failed restart reported success while the unit was still in a start loop\.
* podman \- the application start no longer reports a container as ready while its health is unknown\. A container with a healthcheck now has to be <code>healthy</code>\, even when podman cannot read its healthcheck log\.
* podman \- the application start no longer waits for one\-off containers created by <code>podman\-compose run</code> \(an <code>st\-cli oneoff</code> shell\, a migration\)\. A one\-off that still runs during a restart blocked the unit in a start loop until it exited\. It now keeps running on the old image\, and the restart reuses the pod\.
* podman \- the application start script now times out before systemd\, including while <code>podman\-compose up</code> waits for a <code>depends\_on</code> condition\, and logs the name\, state and health of each container that is not ready\.
* podman \- the application unit restarts after a start that times out\, unless <code>st\_podman\_application\_restart\_policy</code> is <code>no</code>\, and stops restarting after <code>st\_podman\_application\_start\_limit\_burst</code> starts \(4 by default\, <code>0</code> disables the limit\) and stays <code>failed</code>\. A deployment resets this limit before it restarts the unit\.
* podman \- the image pull at each start no longer counts in <code>st\_podman\_application\_timeout</code>\. It has its own limit\, <code>st\_podman\_application\_pull\_timeout</code> \(600 seconds by default\)\. A pull longer than the start timeout killed the unit before its containers were started\.
* st\-cli \- <code>st\-cli bootstrap transfers</code> adds <code>https\://</code> to a <code>DRIVE\_BASE\_URL</code> without a scheme\. Without the scheme\, the Drive file picker popup opened on a URL relative to transfers and the backend rejected Drive imports\. Run <code>st\-cli upgrade</code> to fix an already\-bootstrapped unit\.
* st\-cli \- a rebootstrap of an app with dedicated worker hosts no longer adds the worker hosts to the default core host list\. The core prompt now reads only the core group of the <code>hosts</code> file\. Before\, an accepted default added each worker host to the core group\, for example <code>transfers3 ansible\_host\=\<worker host\></code>\.

<a id="v0-7-2"></a>
## v0\.7\.2

<a id="breaking-changes-3"></a>
### Breaking Changes

* st\-cli \- the repository moved to <code>github\.com/suiteterritoriale/ansible</code> and the image moved to <code>ghcr\.io/suiteterritoriale/st\-cli</code>\. <code>ghcr\.io/suitenumerique/st\-cli</code> gets no new releases after <code>0\.7\.0</code>\. If you run st\-cli from the container image\, replace <code>ghcr\.io/suitenumerique/st\-cli</code> with <code>ghcr\.io/suiteterritoriale/st\-cli</code> in your <code>st\-cli</code> shell alias\, then pull the new image\.

<a id="v0-7-1"></a>
## v0\.7\.1

<a id="minor-changes-4"></a>
### Minor Changes

* cli \- bump ansible\-core to <code>2\.22\.0</code> in the <code>ansible</code> and <code>full</code> extras\. The <code>st\-cli</code> image now deploys with ansible\-core <code>2\.22</code>\. <code>st\-cli</code> now reads a vault file with <code>ansible\-vault decrypt \-\-output \-</code>\, because <code>ansible\-vault view</code> of ansible\-core <code>2\.22</code> replaces the vault password with <code>\$REDACTED\$</code> in its output\.
* cli \- bump pytest to <code>9\.2\.0</code>\.
* cli \- bump typer to <code>0\.29\.2</code>\. Typer now requires pydantic\, so an install of <code>st\-cli</code> also installs the compiled <code>pydantic\_core</code> module\.
* conversations \- add <code>st\_conversations\_frontend\_tag</code> and <code>st\_conversations\_backend\_tag</code>\, which default to <code>st\_conversations\_tag</code>\, to deploy a rebuild of one image\. The workers unit uses the backend tag\.
* conversations\, docs\, drive\, file\_scanner\, keycloak\, meet\, messages\, projects\, transfers \- bump cadvisor to <code>v0\.61\.1</code>\.
* conversations\, docs\, drive\, meet\, messages \- bump caddy to <code>2\.11\.9</code>\.
* docs \- add <code>st\_docs\_frontend\_tag</code>\, <code>st\_docs\_backend\_tag</code> and <code>st\_docs\_yprovider\_tag</code>\, which default to <code>st\_docs\_tag</code>\, to deploy a rebuild of one image \(for example the frontend <code>v5\.6\.1\-1</code> while the backend stays on <code>v5\.6\.1</code>\)\. The workers unit uses the backend tag\.
* drive \- add <code>st\_drive\_frontend\_tag</code> and <code>st\_drive\_backend\_tag</code>\, which default to <code>st\_drive\_tag</code>\, to deploy a rebuild of one image\. The workers unit uses the backend tag\.
* drive \- route <code>/metrics</code> to the backend on the caddy edge\, with the public <code>Host</code> header\. A scraper reads it through the load balancer\, or on the host at <code>127\.0\.0\.1\:\<st\_drive\_port\></code>\. The backend serves it only with <code>PROMETHEUS\_METRICS\_ENABLED\=true</code> and requires the <code>PROMETHEUS\_API\_KEY</code> bearer token\. Two optional lines of <code>st\_drive\_caddy\_env</code> control the route \- <code>CADDY\_METRICS\_IP\_ALLOWLIST</code> limits the client IPs \(default allows all\)\, and <code>CADDY\_METRICS\_HOST</code> sets the <code>Host</code> header \(default <code>st\_drive\_public\_host</code>\)\.
* file\_scanner \- bump file\-scanner to 0\.5\.0\.
* file\_scanner \- publish the worker metrics endpoint \(async scans\, downloads\, webhook deliveries\, dramatiq message metrics\) on <code>st\_file\_scanner\_worker\_metrics\_port</code> \(<code>127\.0\.0\.1\:50801</code> by default\, empty string disables it\)\, and set the worker <code>WORKER\_METRICS\_PORT</code> to match\. It needs file\-scanner 0\.5\.0 or later and is protected by <code>PROMETHEUS\_API\_KEY</code> like the API <code>/metrics</code>\.
* meet \- add <code>st\_meet\_frontend\_tag</code> and <code>st\_meet\_backend\_tag</code>\, which default to <code>st\_meet\_tag</code>\, to deploy a rebuild of one image\.
* meet\, messages \- bump valkey to <code>9\.2\.0</code>\. Valkey <code>9\.2\.0</code> writes the RDB format 81\, which <code>9\.1\.2</code> cannot load\, so valkey <code>9\.1\.2</code> does not start on this data\. For messages\, <code>valkey\_data</code> holds the rspamd Bayes data and history \- make a backup before the upgrade\. To go back to <code>9\.1\.2</code>\, stop the unit first\, because valkey writes the file again when it stops\. Then restore the backup \(messages\) or delete <code>valkey\_data/dump\.rdb</code> \(meet\)\, and deploy the <code>9\.1\.2</code> tag\.
* messages \- add <code>st\_messages\_frontend\_tag</code> and <code>st\_messages\_backend\_tag</code>\, which default to <code>st\_messages\_tag</code>\, to deploy a rebuild of one image\. The workers unit uses the backend tag\.
* messages \- bump rspamd to <code>4\.3\.0</code>\. Upstream disables Phishtank by default\, adds the <code>BAD\_DKIM\_SIGNER</code> and <code>URL\_DISPLAY\_MISMATCH</code> symbols\, and makes the SPF\, DKIM\, DMARC and MIME checks stricter\. The score of a message can change\.
* molecule\-lima \- bump molecule to <code>26\.11\.0</code>\, ansible\-core to <code>2\.22\.0</code> and pyyaml to <code>6\.0\.4</code>\.
* projects \- bump projects to <code>1\.27\.13</code>\. For an attachment that is not an image or a PDF\, the browser now saves the file and does not show it\.
* transfers \- add <code>st\_transfers\_frontend\_tag</code> and <code>st\_transfers\_backend\_tag</code>\, which default to <code>st\_transfers\_tag</code>\, to deploy a rebuild of one image\. The workers unit uses the backend tag\.

<a id="breaking-changes-4"></a>
### Breaking Changes

* cli \- <code>st\-cli</code> now requires Python 3\.13 or later\, because ansible\-core <code>2\.22\.0</code> does not support Python 3\.12\.
* file\_scanner \- file\-scanner 0\.5\.0 replaces the <code>filescanner\_signature\_version</code> and <code>filescanner\_signature\_outdated</code> metrics with <code>filescanner\_clamav\_db\_version</code>\, <code>filescanner\_clamav\_db\_timestamp\_seconds</code> and <code>filescanner\_clamav\_up</code>\, labelled by <code>daemon</code>\, and drops the <code>api\_client</code> label from <code>filescanner\_scan\_duration\_seconds</code>\. Update the dashboards and alerts that use them\, see the \"Upgrading from file\-scanner 0\.4\" section of <code>docs/08\-file\-scanner/01\-file\-scanner\.md</code>\.

<a id="bugfixes-4"></a>
### Bugfixes

* drive\, conversations\, messages \- the workers compose templates no longer glue <code>healthcheck\:</code> to the end of the <code>command\:</code> line\, which made the compose file invalid YAML\. Jinja <code>trim\_blocks</code> ate the newline after the <code>st\_\<app\>\_workers\_beat\_enabled</code> condition\.

<a id="v0-7-0"></a>
## v0\.7\.0

<a id="release-summary-2"></a>
### Release Summary

Allow user to deploy secrets as files on supported apps\. Adds the
<em class="title-reference">st\_\<app\>\_workers\_beat\_enabled</em> on related roles to run beat on one celery host\.
Meet 1\.36\.0\, Drive 0\.25\.3\, Collabora 26\.04\.5\.2\.1\, and multiple minor upgrades\.

<a id="minor-changes-5"></a>
### Minor Changes

* Update aar\-doc to v2\.4\.0
* Update actions/setup\-python digest to 6d4fd22
* Update dependency collabora/code to 26\.04\.3\.2\.1
* Update dependency containers\.podman to v1\.21\.2
* Update dependency pytest\-mock to v3\.17\.0
* Update dependency suitenumerique/drive to v0\.25\.3
* Update dependency suitenumerique/meet to v1\.36\.3
* Update docker\.io/livekit/egress Docker tag to v1\.15\.0
* Update docker\.io/livekit/livekit\-server Docker tag to v1\.13\.10
* Update docker/login\-action digest to 81c6f93
* cli\: the bootstrap of conversations\, drive\, messages and transfers sets <code>st\_\<app\>\_workers\_beat\_enabled</code> so that beat runs on the first workers play host only\.
* conversations\, drive\, messages\, transfers\: add a <code>st\_\<app\>\_workers\_beat\_enabled</code> variable \(default <code>true</code>\) that controls the Celery beat scheduler embedded in the workers container\. Set it to <code>false</code> on every workers host except one to scale the workers without duplicate periodic tasks\.
* docs\, drive\, meet and messages roles \- add <em class="title-reference">st\_docs\_backend\_secret\_files</em>\, <em class="title-reference">st\_docs\_workers\_secret\_files</em>\, <em class="title-reference">st\_drive\_backend\_secret\_files</em>\, <em class="title-reference">st\_drive\_workers\_secret\_files</em>\, <em class="title-reference">st\_meet\_backend\_secret\_files</em>\, <em class="title-reference">st\_messages\_backend\_secret\_files</em> and <em class="title-reference">st\_messages\_workers\_secret\_files</em>\. The role mounts the secret files at <em class="title-reference">/run/secrets</em> and sets <em class="title-reference">\<ENV\>\_FILE</em> in the compose file\.
* podman role \- add <em class="title-reference">st\_podman\_application\_secret\_files\_container\_uid</em> \(default 0\)\. It sets the owner uid\, inside the container\, of <em class="title-reference">secrets</em> and of each secret file\. A non\-zero uid sets the mode of <em class="title-reference">secrets</em> to 2770\.
* podman role \- add <em class="title-reference">st\_podman\_application\_secret\_files</em>\. The role writes each <em class="title-reference">\{env\, src\|content\}</em> item to <em class="title-reference">secrets/\<env\></em>\, deletes stale files\, and removes the directory when the list is empty\. The role manages <em class="title-reference">secrets</em> only when the variable is defined\. The name <em class="title-reference">secrets</em> is reserved\: the role fails if <em class="title-reference">st\_podman\_application\_directories</em> or <em class="title-reference">st\_podman\_application\_files</em> uses it\.
* podman role \- add the <em class="title-reference">content</em> key to the items of <em class="title-reference">st\_podman\_application\_files</em>\. It writes an inline string instead of a <em class="title-reference">src</em> template\.
* podman role \- add the <em class="title-reference">no\_log</em> key to the items of <em class="title-reference">st\_podman\_application\_files</em>\. It hides the value from the task output and the diff\.

<a id="breaking-changes-5"></a>
### Breaking Changes

* docs\, drive\, meet and messages roles \- the role now manages <em class="title-reference">\<app dir\>/secrets</em> and deletes it when the secret file list is empty\. If you used a custom <em class="title-reference">secrets</em> directory\, move it to the new <em class="title-reference">\*\_secret\_files</em> variables\.

<a id="security-fixes-2"></a>
### Security Fixes

* st\-cli hashivault and full extras \- require certifi\>\=2026\.10\.19 to distrust the compromised eMudhra intermediate CAs \(CVE\-2026\-111943\)\.
* st\-cli image \- move to Python 3\.14\.10 \(CVE\-2026\-115557\, CVE\-2026\-114583\) and Alpine ca\-certificates 20261020\-r0 \(CVE\-2026\-111943\) to distrust the compromised eMudhra intermediate CAs\.

<a id="v0-6-0"></a>
## v0\.6\.0

<a id="release-summary-3"></a>
### Release Summary

Adds the Conversations application\, deployable end to end with st\-cli\.
Moves the transfers workers to dramatiq\, following upstream 0\.5\.0\, which
drops celery\: the broker is now <code>WORKER\_BROKER\_URL</code>\, which an upgrade flag
replays\. Probes the file\-scanner worker with the upstream dramatiq
healthcheck and pins file\-scanner 0\.4\.0\. The messages mpa app can run exav
instead of clamav behind rspamd\, and deploys the rspamd bayes classifier
config\. Bumps clamav 1\.5\.4 and rspamd 4\.2\.2\.

<a id="minor-changes-6"></a>
### Minor Changes

* Update clamav/clamav Docker tag to v1\.5\.4
* Update docker\.io/rspamd/rspamd Docker tag to v4\.2\.2
* cli\: add <code>conversations</code> app support to bootstrap\: discrete <code>DB\_\*</code> database prompts\, the <code>AI\_BASE\_URL</code> / <code>AI\_MODEL</code> / <code>AI\_API\_KEY</code> LLM provider prompts\, and <code>CELERY\_RESULT\_BACKEND</code> derived from <code>REDIS\_URL</code>\.
* cli\: transfers\' task broker is <code>WORKER\_BROKER\_URL</code>\, written from the same secret as <code>REDIS\_URL</code>\; the other Django apps keep <code>CELERY\_BROKER\_URL</code>\. The broker needs a Redis 7 or later with eviction disabled\, and the release flag tells the operator to delete the obsolete <code>CELERY\_BROKER\_URL</code> line\, which the env merge never removes\.
* conversations\: add a <code>conversations</code> role that deploys the Conversations application \(suitenumerique/conversations\) as a caddy \+ frontend \+ backend core with a workers sub\-app on the rootless podman base\, with optional LLM catalog and theme files\, and documents the celery beat periodic jobs\.
* file\-scanner\: the worker healthcheck runs the upstream <code>python \-m health</code> module\, which sends a dramatiq ping on a queue only that container consumes and waits for the answer\, instead of a plain broker ping\. It covers the consumer\, a worker thread and the result backend too\, so a worker wedged on a reachable broker is now reported unhealthy\. It needs podman\-compose 1\.5\.0 or later\, and file\-scanner 0\.4\.0\, which the role now pins \(up from 0\.3\.0\: Python 3\.14\.8 for CVE\-2026\-19445 and CVE\-2026\-19553\, and the healthcheck module\)\.
* messages\: deploy the <code>classifier\-bayes\.conf</code> rspamd template in the mpa app\, with autolearn enabled and <code>min\_learns</code> set to 100\.
* messages\: the mpa app can run exav instead of clamav behind rspamd\. Set <code>st\_messages\_mpa\_antivirus\_engine</code> to <code>exav</code> and point <code>st\_messages\_mpa\_exav\_db\_url</code> at a prebuilt <code>\.exavdb</code>\; rspamd keeps its clamav\-type antivirus module because exav speaks the clamd protocol\. clamav stays the default\.
* transfers\: move the workers unit to dramatiq\, following upstream 0\.5\.0\, which drops celery\, celery beat and Flower\. The probe is now <code>python worker\.py \-\-ping</code>\, a dramatiq ping on the queue of that container alone\, where <code>celery inspect ping</code> was a broker broadcast another host\'s worker could answer\. The periodic schedules run inside the worker and a Redis lock elects one to fire them\, so the unit no longer has to be confined to a single host\. Pins <code>st\_transfers\_tag</code> to 0\.5\.0\.

<a id="v0-5-1"></a>
## v0\.5\.1

<a id="minor-changes-7"></a>
### Minor Changes

* Update dependency molecule to v26\.10\.0
* Update dependency typer to v0\.27\.3
* Update docker\.io/caddy Docker tag to v2\.11\.7
* Update ghcr\.io/google/cadvisor Docker tag to v0\.60\.6

<a id="bugfixes-5"></a>
### Bugfixes

* st\-cli \- read\_inventory normalises the section header of the hosts file\. A legacy socks\-proxy group written before 0\.5\.0 now matches the group socks\_proxy\, so the unit targets its hosts again\. An upgrade flag replays messages/\<env\>/socks\-proxy and rewrites the hosts file with the group socks\_proxy and the aliases socks\_proxy\<n\>\.

<a id="v0-5-0"></a>
## v0\.5\.0

<a id="release-summary-4"></a>
### Release Summary

Added file\-scanner and transfers\. Added IP filtering on Keycloak admin path
and Django Admin paths\. Bump podman compose to 1\.6\.0\. Deprecate messages mta\-in\,
added messages pymta\.

<a id="minor-changes-8"></a>
### Minor Changes

* Update dependency ansible\-core to v2\.21\.5
* Update dependency cryptography to v50\.0\.2
* Update dependency molecule to v26\.9\.0
* Update dependency pytest\-mock to v3\.16\.0
* Update dependency python to 3\.14
* Update dependency suitenumerique/meet to v1\.33\.0
* Update docker\.io/livekit/livekit\-server Docker tag to v1\.13\.7
* Update docker\.io/rspamd/rspamd Docker tag to 4\.2\.0
* Update docker\.io/valkey/valkey Docker tag to v9\.1\.2
* Update ghcr\.io/suitenumerique/messages Docker tag to 0\.10\.0
* cli\: <code>st\-cli bootstrap messages</code> bootstraps <code>pymta</code> instead of <code>mta\-in</code>\. The pymta env blob asks for <code>PYMTA\_SMTP\_HOSTNAME</code>\.
* cli\: the keycloak env template no longer sets <code>KC\_HTTP\_ENABLED</code> and <code>KC\_PROXY\_HEADERS</code>\, because the image sets them\. The rendered env requires image tag 0\.10\.0 or later\.
* docs\: add <code>docs/04\-messages/06\-pymta\.md</code>\. The full\-high\-availability example deploys pymta \(<code>playbook\_pymta\.yml</code>\) instead of mta\-in\.
* drive\: the backend healthcheck passes the <code>Host</code> header without inner quotes\. podman\-compose 1\.5\.0 and later exec the <code>CMD</code> list without a shell\, so the quotes reached <code>wget</code> and the probe failed\.
* file\-scanner\: the worker gets a healthcheck that pings the dramatiq broker \(<code>redis\.from\_url\(config\.get\_settings\(\)\.worker\_broker\_url\)\.ping\(\)</code>\)\, run as a <code>CMD</code> list in the distroless image\. Until now the worker had no probe at all\, so a worker left running and silent on an unreachable <code>WORKER\_BROKER\_URL</code> counted as healthy and the async scans never completed\. dramatiq exposes no worker ping\, so this checks the broker connection\, not the consumer\. It requires podman\-compose 1\.5\.0 or later\; on a host that keeps 1\.3\.0 the probe is wrapped in <code>/bin/sh \-c</code>\, which the image has no shell for\, and the unit does not start\.
* file\_scanner role \- add a <code>file\_scanner</code> role deploying the file\-scanner antivirus service \(suitenumerique/file\-scanner\) \- a FastAPI REST API and a dramatiq worker with a bundled ClamAV daemon\, all in one compose unit on the rootless podman base\. Unlike the upstream <code>docker\-compose\.yml</code> the role bundles no Redis \- the dramatiq broker is an external Redis 7\+ prompted at bootstrap \(<code>WORKER\_BROKER\_URL</code>\, routed through the secret backend since it can embed a password\)\, consistent with every other app of the collection\. No PostgreSQL\, S3 or IdP needed\; used by Transfers to scan completed uploads\. The worker\'s download scratch is a host directory \(<code>downloads/</code> under the application directory\, so the space is accounted for and can be put on its own filesystem\) and its concurrency defaults to 1 process x 4 threads against upstream\'s 2 x 8 \(<code>st\_file\_scanner\_worker\_processes</code> / <code>st\_file\_scanner\_worker\_threads</code>\) because every in\-flight job holds a full copy of the file it scans\, and clamd spools the same bytes again\, so the default bounds a scan burst at \~17 GB of transient disk instead of \~64 GB\.
* file\_scanner\: optional second malware engine \- <code>st\_file\_scanner\_exav\_enabled</code> adds an exav daemon \(<code>ghcr\.io/sylvinus/exav</code>\) to the compose unit\, on the clamd protocol like clamav\. Deploying it changes no verdict by itself\: the application reaches it once <code>EXAV\_HOSTS</code> and <code>DEFAULT\_SCANNERS</code> name it in <code>st\_file\_scanner\_env</code>\. It ships no signature database\, so point <code>EXAV\_DB\_URL</code> at a prebuilt <code>\.exavdb</code> \(loads in seconds\)\; without it the daemon waits for signatures and stays unhealthy\, which is why the API and the worker are ordered after exav but never gated on its health\. Compiling the signatures the bundled clamav keeps fresh is the other path\, at \~3\.6 GB of RAM on every start and a raised <code>st\_file\_scanner\_timeout</code>\. The clamav defaults also gain <code>MaxScanTime</code> and <code>AlertExceedsMax</code>\, without which clamd answers OK on a scan it could not finish and the file is reported clean unscanned\.
* file\_scanner\: the clamav container is now configurable through a new <code>st\_file\_scanner\_clamav\_env</code> blob\, empty by default and falling back to the role\'s built\-in tuning \(the image maps <code>CLAMD\_CONF\_\<Option\></code>/<code>FRESHCLAM\_CONF\_\<Option\></code> lines onto clamd\.conf/freshclam\.conf\)\. The default raises clamd\'s size caps \(<code>StreamMaxLength</code>/<code>MaxFileSize</code>/<code>MaxScanSize</code> to 2200M\) above the scanner\'s 2 GiB <code>MAX\_URL\_SIZE</code> — with clamd\'s stock limits a big file either failed mid\-INSTREAM on every retry or\, above MaxFileSize/MaxScanSize\, was skipped and reported clean without being scanned\.
* keycloak\: add <code>st\_keycloak\_http\_port</code> \(default <code>50201</code>\) and <code>st\_keycloak\_management\_port</code> \(default <code>50202</code>\)\. The default compose template sets <code>KC\_HTTP\_PORT</code> and <code>KC\_HTTP\_MANAGEMENT\_PORT</code> from them\, so with <code>network\_mode\: host</code> Keycloak listens on <code>127\.0\.0\.1\:50201</code> behind Caddy and the management interface \(<code>/health</code>\, <code>/metrics</code>\) listens on <code>50202</code> instead of <code>9000</code>\, inside the <code>502xx</code> block of the collection port scheme\. Update firewall rules and Prometheus scrape targets that used port <code>9000</code>\. The compose <code>environment</code> block sets <code>PORT</code>\, <code>KC\_HTTP\_PORT</code> and <code>KC\_HTTP\_MANAGEMENT\_PORT</code> and overrides these keys in <code>st\_keycloak\_env</code>\; use the role variables instead\.
* keycloak\: document the <code>KEYCLOAK\_ADMIN\_IP\_ALLOWLIST</code> and <code>KEYCLOAK\_TRUSTED\_PROXIES</code> variables of the image\, and the host ports the image binds with <code>network\_mode\: host</code>\.
* messages\: add the <code>pymta</code> component \(<code>ghcr\.io/suitenumerique/messages\-mta\-in\-py</code>\)\, a pure\-Python inbound MTA that replaces mta\-in\. It runs with <code>network\_mode\: host</code>\. The role sets <code>PYMTA\_SMTP\_BIND\_PORT</code> from <code>st\_messages\_pymta\_port</code> \(default <code>50425</code>\)\, binds the metrics endpoint to <code>127\.0\.0\.1</code> on <code>st\_messages\_pymta\_metrics\_port</code> \(default <code>50426</code>\)\, and enables STARTTLS from <code>st\_messages\_pymta\_starttls\_certificate\_path</code>\.
* messages\: the workers compose template runs the Celery ping healthcheck as a <code>CMD</code> list instead of <code>CMD\-SHELL</code>\, so it works with the distroless backend image that has no shell\. With podman\-compose 1\.3\.0 the list still runs through <code>/bin/sh</code>\, so the behavior on a host that keeps 1\.3\.0 is unchanged\.
* podman role\: the application start script now fails when <code>podman\-compose up \-d</code> created fewer containers than the compose file declares\. It can exit 0 having skipped a service whose <code>depends\_on</code> it gave up waiting for\, and the unit then reported every container healthy with half the stack missing \- a file\-scanner whose API and worker were never created while systemd showed the service as running\.
* podman\: the role installs podman\-compose <code>1\.6\.0\-1</code>\, resolved on snapshot\.debian\.org from <code>st\_podman\_compose\_version</code>\, instead of the trixie package 1\.3\.0\. The role installs a package from an operator URL when you set <code>st\_podman\_compose\_deb\_url</code> and <code>st\_podman\_compose\_deb\_checksum</code>\. The checksum is required\. Version 1\.3\.0 runs every compose healthcheck through <code>/bin/sh \-c</code>\; 1\.5\.0 and later exec a <code>CMD</code> list directly\, so images without a shell can have a healthcheck\. The install step does not restart any unit\; a container gets the new form when its unit restarts\. A host that already has a newer version keeps it\.
* st\-cli \- add <code>file\-scanner</code> app support to bootstrap with its own non\-Django questionnaire \(external dramatiq broker URL\, caller public keys in <code>JWT\_ISSUER\_KEYS</code>\, generated Ed25519 webhook signing seed and /metrics bearer token kept in the vault\, optional <code>ALLOWED\_URL\_HOSTS</code> allowlist and the separate <code>SSRF\_ALLOWED\_HOSTS</code> list of hosts allowed to resolve to a private address\, which must name the webhook callback host as well as any internal object store\, because one SSRF\-guarded client serves both legs of an async job\)\. Inventory group names are dash\-normalised \(<code>\[file\_scanner\]</code>\, alias <code>file\_scanner1</code>\) so ansible stops warning about invalid group characters\. The pre\-bootstrap Requirements box is now app\-tailored via a <code>requirements</code> list in each app manifest \(file\-scanner shows only its hosts\, broker and caller keys\, keycloak no Redis/S3/OIDC ones\, messages adds OpenSearch and MX/SPF/DKIM DNS prep\, meet the LiveKit/TURN domains\)\; the list is mandatory per app manifest\, replacing the old generic one\.
* st\-cli \- add <code>transfers</code> app support \(backend core \+ workers\) to bootstrap\, reusing the django\-lasuite base env with transfers\-specific overrides \(<code>transfers\.settings</code> module\, frontend Caddy S3 origin\, <code>USE\_X\_FORWARDED\_FOR</code>\, optional Drive file\-picker integration\, and an optional file\-scanner / antivirus integration — the <code>SCAN\_\*</code> keys with the EdDSA signing key kept in the vault and the tuning knobs left to their upstream defaults unless answered\)\.
* st\-cli \- new <code>generate\-keypairs APP ENV</code> command minting Ed25519 caller keypairs for the file\-scanner JWT auth \(pure\-python RFC 8032 derivation\, no crypto dependency\) \- asks an issuer name per keypair and prints a wiring summary with the <code>JWT\_ISSUER\_KEYS</code> value \(merged with the bootstrapped unit\'s existing keys\) and each caller\'s private key\, shown once and never stored\. Its <code>\-s/\-\-signing\-key</code> flag mints file\-scanner\'s own webhook signing seed \(<code>JWT\_SIGNING\_KEY</code>\) instead\, printing the seed and the public half advertised at <code>/\.well\-known/jwks\.json</code> \- for the <code>hashi\_vault</code> backend\, which generates nothing\, and for key rotation \(<code>bootstrap</code> generates that seed itself on the ansible\-vault backend\)\.
* transfers role \- add a <code>transfers</code> role deploying the Transfers application \(suitenumerique/transfers\) \- a Django backend\, a Caddy\-served React frontend and an optional Celery worker \(with the beat scheduler embedded\) \- on the rootless podman base\, with S3\-backed uploads and OIDC login\.
* transfers\: the worker gets the Celery ping healthcheck as a <code>CMD</code> list\, replacing <code>healthcheck\: disable\: true</code>\. The probe was disabled because podman\-compose 1\.3\.0 wraps even a <code>CMD</code> list in <code>/bin/sh \-c</code>\, which the distroless backend image has no shell for\; 1\.5\.0 and later exec it directly\. The ping is a broadcast on the broker\, so with several hosts on one Redis another host\'s worker can answer for this one\.

<a id="breaking-changes-6"></a>
### Breaking Changes

* keycloak\: the default compose template sets <code>PORT</code> instead of <code>KC\_HTTP\_PORT</code>\, because the <code>messages\-keycloak</code> image now runs Caddy in front of Keycloak and Caddy owns the public port\. The role requires image tag 0\.10\.0 or later \(messages PR \#793\)\, and the default tag is now 0\.10\.0\. A custom <code>st\_keycloak\_compose\_template</code> must set <code>PORT</code>\, <code>KC\_HTTP\_PORT</code> and <code>KC\_HTTP\_MANAGEMENT\_PORT</code> too\.

<a id="deprecated-features"></a>
### Deprecated Features

* cli\: <code>st\-cli bootstrap</code> no longer offers <code>mta\-in</code> and <code>\-c mta\-in</code> is not a valid target\. Existing <code>mta\-in</code> units still work with <code>deploy</code>\, <code>remote</code>\, <code>generate</code> and <code>upgrade</code>\.
* messages\: the <code>mta\-in</code> \(Postfix\) component and its <code>st\_messages\_mta\_in\_\*</code> variables are deprecated in favour of <code>pymta</code>\. The role prints a warning when <code>st\_messages\_mta\_in\_enabled</code> is true\. See <code>docs/04\-messages/06\-pymta\.md</code> for the migration steps\.

<a id="v0-4-0"></a>
## v0\.4\.0

<a id="release-summary-5"></a>
### Release Summary

Added cli rebootstrap and improve upgrades\, added an IP filtering setup in front of Django Admins paths\, bump drive\, docs and meet\.

<a id="minor-changes-9"></a>
### Minor Changes

* Update dependency suitenumerique/docs to v5\.6\.1
* Update dependency suitenumerique/drive to v0\.22\.0
* Update dependency suitenumerique/meet to v1\.31\.0
* Update docker\.io/collabora/code Docker tag to 26\.04\.3\.2\.1
* Update docker/build\-push\-action digest to c3c9e26
* Update docker/setup\-buildx\-action digest to f87e599
* Update docker/setup\-qemu\-action digest to 9901266
* cli\: <code>\@openbao\(\)</code> markers typed into a provider prompt are expanded\. <code>st\-cli version</code> prints the pin warning once\.
* cli\: <code>doctor</code> diffs the committed env blobs against the current templates and no longer reports <code>st\_\*</code> vars absent from the role spec\.
* cli\: <code>st\-cli bootstrap</code> on an existing unit replays the questionnaire pre\-filled from the committed tree and merges the result\. Secrets are never rotated\.
* cli\: <code>st\-cli deploy</code> resolves every target host before it deploys a component\. A wrong <code>\-c</code> and <code>\-H</code> pair or an empty inventory now fails before any deploy\.
* cli\: <code>st\-cli upgrade</code> no longer runs <code>pipx upgrade</code> itself\. It prints the install command and stops\.
* cli\: <code>upgrades\.yml</code> accepts <code>version\: next</code> for the flag of an unreleased change\. <code>make version</code> replaces it with the release version\. A <code>next</code> flag replays on every <code>st\-cli upgrade</code> run and never blocks <code>deploy</code>\.
* cli\: <code>upgrades\.yml</code> declares per\-release rebootstrap flags \(<code>apps</code>\, <code>components</code>\, <code>full\_replay</code>\, <code>warnings</code>\) and a <code>baseline</code> stamp\. <code>doctor</code> reports them\, <code>deploy</code> refuses to run until they are cleared\, <code>st\-cli upgrade</code> replays the flagged units and prints the manual steps\.
* cli\: fix the README\, <code>CLAUDE\.md</code> and help texts\. <code>podman rmi</code> removes the image\. <code>st\-cli upgrade</code> does not upgrade the CLI itself\. <code>ST\_CLI\_NO\_UPSTREAM\_CHECK</code> also disables the upstream gate of <code>st\-cli upgrade</code>\.
* cli\: remove dead code\, merge duplicate helpers\, and trim the docstrings to the why\-only rule\. <code>pyproject\.toml</code> commits the ruff rule set\. The <code>ansible</code> extra pins the same <code>ansible\-core</code> as <code>full</code>\.
* cli\: the <code>link</code> key of a flag is optional\. The CLI derives the CHANGELOG anchor from the flag version\.
* cli\: the drive bootstrap writes <code>st\_drive\_caddy\_env</code> and literal S3 values\, like meet and docs\. A 0\.4\.0 flag makes <code>st\-cli upgrade</code> replay drive and print the manual steps\.
* docs\, drive\, meet\: the caddy edge now walks <code>X\-Forwarded\-For</code> right to left \(<code>trusted\_proxies\_strict</code>\)\. A client can no longer set its own client IP with a prepended <code>X\-Forwarded\-For</code> entry\. Django still receives the same <code>X\-Forwarded\-For</code> header as before\.
* docs\, drive\, meet\: the caddy edge reads two optional keys in <code>st\_\<app\>\_caddy\_env</code>\: <code>CADDY\_ADMIN\_IP\_ALLOWLIST</code> \(space\-separated CIDR list of client IPs allowed on <code>/admin</code>\, default allows all\) and <code>CADDY\_TRUSTED\_PROXIES</code> \(proxies whose <code>X\-Forwarded\-For</code> sets the client IP\, default <code>private\_ranges</code>\, the previous hard\-coded value\)\.
* docs\: the example playbooks set the caddy env for drive and meet\. Renovate groups the caddy bumps in one PR\.
* drive\: a <code>drive\-caddy</code> container now owns <code>st\_drive\_port</code> and proxies the frontend\, the backend and the S3 media routes\, like docs and meet\. <code>st\_drive\_nginx\_template</code> and the <code>st\_drive\_s3\_\*</code> vars are replaced by <code>st\_drive\_caddy\_env</code> \(<code>CADDY\_S3\_\*</code>\)\, <code>st\_drive\_caddy\_image</code> and <code>st\_drive\_caddy\_tag</code>\.
* drive\: the collabora compose file no longer sets a healthcheck\. The 26\.04\.3 image has no shell\, and podman\-compose 1\.3\.0 wraps every compose test in <code>/bin/sh \-c</code>\. Podman applies the <code>HEALTHCHECK</code> of the image \(<code>coolwsd \-\-probe</code>\) instead\. A custom <code>st\_drive\_collabora\_compose\_template</code> must drop its <code>healthcheck</code> block too\.

<a id="bugfixes-6"></a>
### Bugfixes

* cli\: <code>st\-cli reset \-H \<alias\></code> redeploys only the selected host\. It redeployed the component on every host\.
* cli\: a blank <code>AWS\_S3\_REGION\_NAME</code> answer on a rebootstrap removes the key and warns\, instead of writing an empty value\.

<a id="v0-3-1"></a>
## v0\.3\.1

<a id="minor-changes-10"></a>
### Minor Changes

* Update dependency suitenumerique/docs to v5\.5\.0
* Update dependency suitenumerique/meet to v1\.29\.0
* Update dependency typer to v0\.27\.2
* Update docker\.io/livekit/livekit\-server Docker tag to v1\.13\.6
* Update docker/setup\-buildx\-action digest to 37fe631

<a id="v0-3-0"></a>
## v0\.3\.0

<a id="release-summary-6"></a>
### Release Summary

Adds two new applications\: Docs \(impress\, with workers and yprovider
sub\-apps\) and Projects \(a Planka fork\)\, both deployable end to end with
st\-cli\. The bootstrap \"Requirements\" checklist is now app\-aware\, and
several dependencies were bumped \(meet 1\.27\.0\, messages 0\.9\.0\, LiveKit\)\.

<a id="minor-changes-11"></a>
### Minor Changes

* 1. added docs app support to st\-cli
* \(docs\) added the docs role\, deploying the Docs \(impress\) application as a caddy \+ frontend \+ backend core\, with workers and yprovider sub\-apps
* \(projects\) new <code>projects</code> role and st\-cli support to deploy Projects \(<code>suitenumerique/projects</code>\, a Planka fork\) — a single Sails\.js container with external PostgreSQL\, OIDC\-enforced SSO \(Keycloak/ProConnect provider switch\) and optional S3\-backed uploads\; <code>st\-cli bootstrap projects \<env\></code> / <code>st\-cli deploy projects \<env\></code> behave like the other apps\.
* \(st\-cli\) the bootstrap \"Requirements\" checklist is now app\-aware — each app declares the external infrastructure it needs via a <code>requirements</code> manifest key — so <code>projects</code> and <code>keycloak</code> operators are no longer told to provision a Redis they never use\.
* Update dependency molecule to v26\.8\.0
* Update dependency suitenumerique/meet to v1\.27\.0
* Update dependency suitenumerique/messages to v0\.9\.0
* Update dependency typer to v0\.27\.1
* Update docker\.io/livekit/egress Docker tag to v1\.14\.1
* Update docker\.io/livekit/livekit\-server Docker tag to v1\.13\.5

<a id="bugfixes-7"></a>
### Bugfixes

* \(st\-cli\) the <code>vars\.yml</code> header no longer claims secrets are stored in an encrypted <code>vault\.yml</code> when the hashi\_vault \(OpenBao\) backend is in use\, where no <code>vault\.yml</code> is written and secrets are referenced by lookup\.

<a id="new-plugins-1"></a>
### New Plugins

<a id="callback"></a>
#### Callback

* suitenumerique\.st\.compact \- Compact one\-line\-per\-task output with a live pending line on a TTY\.

<a id="v0-2-2"></a>
## v0\.2\.2

<a id="minor-changes-12"></a>
### Minor Changes

* Update docker\.io/clamav/clamav Docker tag to v1\.5\.4
* Update docker\.io/rspamd/rspamd Docker tag to v4\.1\.4
* Update docker\.io/valkey/valkey Docker tag to v9\.1\.1
* Update docker/login\-action digest to dbcb813
* cli\: <code>st\-cli upgrade</code> now checks upstream first and\, without pipx \(container installs\)\, tells the user to run <code>docker pull ghcr\.io/suitenumerique/st\-cli\:latest</code> and re\-run <code>st\-cli upgrade</code> instead of the pip hint
* cli\: the behind\-upstream warning on other commands now branches on pipx — without pipx it names the exact <code>docker pull ghcr\.io/suitenumerique/st\-cli\:latest</code> command to run before <code>st\-cli upgrade</code>
* plugins\: the compact callback now prints the <code>msg</code> of a <code>debug</code> task in a green box in place of the ok line and the JSON dump

<a id="bugfixes-8"></a>
### Bugfixes

* cli\: only push latest on new tags to follow the st\-cli collection tags
* plugins\: the compact callback no longer concatenates the pending task lines on one row when a task runs on multiple hosts\, and it keeps a live pending line while other hosts still run

<a id="v0-2-1"></a>
## v0\.2\.1

<a id="minor-changes-13"></a>
### Minor Changes

* callback\: added the suitenumerique\.st\.compact stdout callback\, one line per task and host\, a live progress line on a TTY\, diffs for changed tasks\, and full default\-style error output
* cli\: the generated ansible\.cfg now selects suitenumerique\.st\.compact as the stdout callback
* cli\: the generated ansible\.cfg silences the Python interpreter discovery warning with <code>interpreter\_python \= auto\_silent</code>

<a id="v0-2-0"></a>
## v0\.2\.0

<a id="release-summary-7"></a>
### Release Summary

Adds support for meet recordings\, fix openbao markers on st\-cli bootstrap
and multiple versions upgrades\.

<a id="minor-changes-14"></a>
### Minor Changes

* Update actions/checkout digest to 3d3c42e
* Update actions/setup\-python action to v7
* Update dependency ansible\.posix to v2\.2\.2
* Update dependency containers\.podman to v1\.20\.2
* Update dependency suitenumerique/meet to v1\.23\.0
* Update docker\.io/livekit/livekit\-server Docker tag to v1\.13\.4
* Update docker/login\-action digest to abd2ef4
* meet\: added custom logo handling
* meet\: separated egress component and added recording feature to bootstrap

<a id="bugfixes-9"></a>
### Bugfixes

* cli\: allow \@openbao markers on non\-secret fields

<a id="v0-1-1"></a>
## v0\.1\.1

<a id="minor-changes-15"></a>
### Minor Changes

* Added Renovate configuration \(<code>renovate\.json5</code>\) and renovate Makefile target
* Pinned the st\-cli and molecule\-lima Python dependencies to exact versions
* Update actions/checkout action to v7
* Update dependency restic/restic to v0\.19\.1
* Update docker/build\-push\-action action to v7
* Update docker/login\-action action to v4
* Update docker/metadata\-action action to v6
* Update docker/setup\-buildx\-action action to v4
* Update docker/setup\-qemu\-action action to v4

<a id="bugfixes-10"></a>
### Bugfixes

* Fixed restic install task for upgrade workflow

<a id="v0-1-0"></a>
## v0\.1\.0

<a id="release-summary-8"></a>
### Release Summary

Added st\-cli to manage LST environments bootstraps and deployments\, refactored roles to make single\-host deployments easier\, started the CHANGELOG dance\.

<a id="major-changes"></a>
### Major Changes

* cli\: added st\-cli \#27
* roles\: refactor every uid\, gid and ports to allow single\-host deployments \#26

<a id="minor-changes-16"></a>
### Minor Changes

* changelog\: added antsibull\-changelog config\, Makefile targets and CI job \#13
