---
title: "Five Minutes to Hyper-V: Migrating VMware VMs with the NetApp Shift Toolkit"
date: 2026-07-30
tags: [NetApp, Shift Toolkit, ONTAP, FlexClone, Hyper-V, VMware, Migration, AFF A300, Zero to VCAP, HumbledGeeks]
draft: true
---

<!-- ============================================================
GROUND-TRUTH NOTES (read before editing):
- Source of truth is the runbook at
  infra-automation/netapp/netapp-shift-vmware-to-hyperv/netapp-shift-vmware-to-hyperv.md
  Every command, IP, hostname and outcome in this post came from that file. Do not
  invent values; if something is not in the runbook, it did not happen on this build.
- STYLE RULE, set by Allen 2026-07-30: NO EM DASHES ANYWHERE in the published body,
  including image captions. Use commas, periods, parentheses or semicolons instead.
  Also avoid the one-sentence dramatic paragraph, the "Here is the thing" opener, and
  the colon-then-payoff construction. It reads as AI-written. Prefer flowing
  paragraphs. Keep bold for genuine warnings only, not for emphasis sprinkling.
- TONE IS THE POINT. Allen asked for heartfelt, NOT an attack on Broadcom. He is a
  Broadcom Knight and the series is built on VCF. The frame is trusted-advisor
  honesty: some customers are staying on VMware, some are evaluating alternatives,
  and knowing both paths is the job. Any edit that turns this into a Broadcom
  takedown is wrong.
- Companion / contrast piece is the VCF 9.1 Lifecycle post (ID 2595, LIVE). That post
  is the "stay and modernize" path; this one is the "there are other doors" path.
- HONESTY SPINE, must survive edits: the conversion is ~5 minutes, the PREREQUISITES
  are a project. And the migrate job reported Success while the guest was islanded
  (Phase 13). Do not let this read as a click-and-go miracle.
- 3 SCREENSHOTS the runbook references DO NOT EXIST in the source images/ folder
  (11-credssp-failure.jpg, 13d-esxi-4095-security.jpg, 13d-guest-vlan-tag.jpg).
  Those references were REMOVED per Allen; those steps are prose + code only. Do not
  re-add them unless the shots actually get recaptured.
- NAMES AND IPs STAY VISIBLE. Decided by Allen: no redaction (humbledgeeks.com, dc3-*,
  10.103.x, admin.allen), same as the VVF post. Phase 13 depends on the real values
  being readable. Still eyeball every shot for a cleartext PASSWORD before publishing.
============================================================ -->

My [last post](https://humbledgeeks.com/vcf-91-lifecycle-one-control-plane-and-the-real-work-to-get-there/) was about lifecycle management in VCF 9.1, one control plane replacing two, and the honest work it takes to get there. I stand behind every word of it. VCF 9.1 is a genuinely good platform, I have spent this whole *Zero to VCAP* series building on it, and I just earned my Broadcom Knighthood on the back of that lab. That series is not a marketing exercise for me. I built the FlexPod, licensed it, wired it into Active Directory, ran Kubernetes on it, and then upgraded the whole thing, and I wrote up every wrong turn along the way because the wrong turns were the useful part. When I say the platform is good, I am saying it as someone who has had his hands inside it at two in the morning.

So I want to be careful about how I say this next part, because it is not a complaint and it is not a prediction. It is just what my calendar looks like right now. Not every customer is staying.

Some of the people I work with are doing exactly what that last post described. They are planning the 8.0 U3 to VCF 9.1 path, working through the prerequisites, moving forward on VMware. Others are asking a different question and asking it seriously, which is simply "what else is out there?" A few are doing both at the same time, keeping VCF where it earns its keep while moving a slice of the estate somewhere else. All three of those are reasonable places to be, and I do not think it is my job to talk anyone out of any of them.

Which platform is right was never really my question to answer anyway. It belongs to the customer, and they answer it with budget cycles, renewal dates, staffing, and a hundred other things I do not sit in the room for. My job as a trusted advisor is narrower than that, and honestly more useful. Whichever door they walk through, they should walk through it with their eyes open and on a path that actually works. That means I need to have done the thing myself before I put my name on it, because "I read a datasheet once" is not advice.

So I built the other path in my lab. What follows is migrating a VMware VM to Hyper-V using the NetApp Shift Toolkit, on real AFF A300 hardware, with AD, DNS and ONTAP already in place. It is the working build order, and it goes top to bottom. Where I hit something that failed in a way that did not look like its own cause, and that happened more than once, I left the failure in rather than editing it out.

---

## The pitch, and why I did not believe it

The NetApp Shift Toolkit converts a VMware VM into a Hyper-V VM. That is not novel on its own, because cross-hypervisor conversion tools have existed forever and most of them share the same problem. They copy. You are moving every block of every VMDK across the wire, rewriting it into a new format on the other side, and the clock is set by how much data you have. A modest VM is a coffee break, a real workload is a maintenance window, and a fleet is a project plan with a Gantt chart.

Shift does not copy. The conversion I ran end to end finished in about five minutes, and the part that actually turned VMDKs into VHDX files took seconds. Not seconds per gigabyte. Seconds, full stop. The five minutes was almost entirely the post-conversion config scripts running inside the guest.

When I first read that number I assumed it was a marketing figure measured against a 10 GB test VM. It is not. It is a physics number, and once you understand where it comes from it stops being surprising and starts being fairly obvious.

---

## FlexClone is the whole trick

This is the one thing to understand first, because everything else in this post is downstream of it. Shift converts at the ONTAP volume level using [FlexClone](https://docs.netapp.com/us-en/ontap/volumes/flexclone-efficient-copies-concept.html). The source VMDKs and the destination VHDX files live on the same ONTAP volume, and Shift clones and converts in place. No ONTAP, no Shift.

Because the destination is a FlexClone of the source volume, no VM data crosses the network or is copied on disk. ONTAP makes a near-instant, space-efficient clone, which is a metadata operation, and Shift rewrites only the disk format, VMDK to VHDX, and the VM configuration. A move that would take hours completes in seconds because the bytes never move. They were already there.

There is a nice side effect to this. The source VM is never touched, so the original stays powered off as a fallback, which is also why source and destination must be the same array and the same volume. If the migrated VM comes up wrong you power the original back on and you are exactly where you started. That is a much better rollback story than restoring from backup and explaining the outage.

Mechanically it is one volume, two protocols. The volume is read over NFSv3 by ESXi as the source datastore, and served over SMB3 through an NTFS-style qtree to Hyper-V as the destination. Getting both protocols healthy on one domain-joined SVM, plus the two DNS records that are easy to overlook, is the whole game, and it is what Phases 1 through 3 set up.

That is also where the honesty comes in, so let me put it up front rather than bury it. The conversion is five minutes. The prerequisites are a project. If that sounds familiar it should, because it is the same shape as my lifecycle post. The steady state is genuinely simple and getting to the steady state is real work. I would rather tell you that now than let you find out at 11 PM on a Saturday.

---

## Does this even apply to you?

Before you invest a weekend, check the qualifier, because Shift is not a universal migration tool. It is a very good tool for a specific shape of environment.

You are a candidate if you already own NetApp ONTAP, because no ONTAP means no FlexClone and no Shift. This is not a "works better with" situation, it is the mechanism. Your VMDKs also need to live on an NFS datastore served from that array, specifically NFSv3, since Shift does not see NFSv4.1 datastores. And source and destination have to be able to share one volume on one array, because a FlexClone cannot span systems. Different arrays means there is no clone path at all and you are back to copying, which is the exact slow thing this tool exists to avoid.

If you are all Fibre Channel, or your VMs live on a competitor's array, or you are trying to migrate between two different NetApp systems, this particular magic is not available to you. I would rather you know that in paragraph twelve than in hour six.

If you do have NetApp arrays and your VMDKs are on NFS, though, you may be in genuinely good shape and not know it yet. That is a conversation worth having with whoever owns your storage.

Grab the coffee. Here is the whole build.

---

## The lab

Everything below ran on real hardware, an AFF A300 with a live domain and an actual vCenter, not a canned demo.

| Role | Host / Object | IP |
|------|---------------|-----|
| vCenter 8.0 U3 | dc3-hst-mgmt1.humbledgeeks.com | 10.103.16.10 |
| NetApp AFF A300 (mgmt) | dc3-stg-a300.humbledgeeks.com | 10.103.12.30 |
| ONTAP nodes | AFF-A300-01 / AFF-A300-02 | |
| Domain Controller 1 / DNS | dc3-srv-core01.humbledgeeks.com | 10.103.20.11 |
| Domain Controller 2 / DNS | dc3-srv-core02.humbledgeeks.com | 10.103.20.12 |
| AD domain | humbledgeeks.com | |
| Storage VM | svm0 (CIFS server SVM0) | |
| SMB data LIFs | lif_svm0_1480 / lif_svm0_3288 | 10.103.15.133 / .134 |
| NFS datastore LIF | n1_nfs_lif01 | 10.103.15.131 |
| Source datastore | nfs_ds04 (NFSv3) | |
| Volume / qtree / share | nfs_ds04 / netapp_shift | /nfs_ds04/netapp_shift |
| Shift host | dc3-jmp-shift.humbledgeeks.com | 10.103.253.200 |
| Hyper-V host | dc3-hst-hyperv.humbledgeeks.com | 10.103.16.12 |

Shift Toolkit version: 8.0P2.

---

## Phase 1: DNS, the quiet backbone

I am starting with DNS because DNS is where I lost the most time, and because DNS failures here do not look like DNS failures. They look like everything else. Two record sets have to exist.

### 1a. Reverse (PTR) records for the domain controllers

The ONTAP CIFS domain join performs a GSSAPI/SASL bind that validates the DC by reverse lookup. With no PTR record the bind fails with a "Local error" and the join simply never completes. Nothing in that error says DNS.

Run this on a DC, elevated. The reverse zone usually already exists, so skip the zone-create line if it does.

```
Add-DnsServerPrimaryZone -NetworkID "10.103.20.0/24" -ReplicationScope "Domain" -DynamicUpdate Secure
Add-DnsServerResourceRecordPtr -ZoneName "20.103.10.in-addr.arpa" -Name "11" -PtrDomainName "dc3-srv-core01.humbledgeeks.com"
Add-DnsServerResourceRecordPtr -ZoneName "20.103.10.in-addr.arpa" -Name "12" -PtrDomainName "dc3-srv-core02.humbledgeeks.com"
```

### 1b. Forward (A) records for the SMB server

Clients reach the share by the SMB server name, and that name has to resolve to the SVM's data LIFs rather than the management IP. ONTAP does not create this record for you unless dynamic DNS registration is configured on the SVM, so add it statically. Register every SMB-capable data LIF under the one name so you get round-robin resiliency.

```
Add-DnsServerResourceRecordA -ZoneName "humbledgeeks.com" -Name "SVM0" -IPv4Address "10.103.15.133"
Add-DnsServerResourceRecordA -ZoneName "humbledgeeks.com" -Name "SVM0" -IPv4Address "10.103.15.134"
```

### 1c. Verify both directions

```
Resolve-DnsName 10.103.20.11 -Type PTR
Resolve-DnsName svm0.humbledgeeks.com
```

Reverse returns the DC FQDN and forward returns both .133 and .134.

![Creating the two DC reverse (PTR) records, then confirming them. Missing PTRs are the single most common cause of the ONTAP domain join failing with a "Local error."](images/1a-ptr-records.jpg)

![From the ONTAP CLI, a reverse lookup of the DC IP now returns the DC FQDN, proving the PTR path the CIFS GSSAPI bind depends on works before I attempt the join.](images/1c-verify-reverse.jpg)

![Forward resolution of the host and SVM0 A records from a DC. SVM0 must resolve to the SMB data LIFs, not the management IP, or clients cannot reach the share by name.](images/1c-verify-forward.jpg)

---

## Phase 2: ONTAP storage

Everything here builds on one ONTAP volume, `nfs_ds04`, and the "same array, same volume" rule is not a preference. It is what makes Shift fast.

Inside that volume you create a qtree, effectively a directory with its own security style, to hold the converted VHDX. This matters more than it sounds. An NFS datastore is typically a UNIX-security-style volume, while a VHDX served to Hyper-V over SMB needs NTFS-style permissions. So you carve a qtree in the same volume and set it to NTFS. When Shift runs it FlexClones from the source NFS datastore straight into that NTFS qtree in the same volume, metadata only with no data movement, which is why the conversion lands in seconds instead of hours.

One consequence to plan for at scale is that this step is per-datastore. Every NFS datastore you want to migrate VMs from needs its own NTFS qtree created inside it the same way.

On my build `svm0` already served NFS, SMB and iSCSI, and `nfs_ds04` already existed, so step 2a below is the from-scratch pattern rather than a capture from this run.

### 2a. The source NFS volume and datastore

```
volume create -vserver svm0 -volume nfs_ds04 -aggregate <aggregate> -size <size> -security-style unix -junction-path /nfs_ds04
volume show -vserver svm0 -volume nfs_ds04 -fields state,size,junction-path,security-style
```

Then mount `/nfs_ds04` in vCenter from an SVM data LIF as an NFSv3 datastore.

### 2b. NTFS qtree on that same volume

Security style decides how ONTAP evaluates permissions on files in the qtree. NTFS style stores and enforces Windows ACLs, which is exactly what Hyper-V and SMB3 expect. A unix-style or mixed-style qtree surfaces later as permission problems on the VHDX that look like storage errors, so set it explicitly at create time.

```
volume qtree create -vserver svm0 -volume nfs_ds04 -qtree netapp_shift -security-style ntfs
```

### 2c. Disable SMB export-policy enforcement on the SVM

Advanced privilege. Left enabled, the export policy blocks the Hyper-V host from the share even when everything else is right.

```
set -privilege advanced
vserver cifs options modify -vserver svm0 -is-exportpolicy-enabled false
set -privilege admin
```

### 2d. Create the continuously-available CIFS share

Continuously available (CA) is required for [Hyper-V over SMB3](https://docs.netapp.com/us-en/ontap/smb-hyper-v-sql/continuously-available-share-hyper-v-concept.html), and it is more than a checkbox. A running VM holds its VHDX open over SMB the entire time it runs. CA lets the SMB client transparently recover that open handle if the connection blips or a data LIF fails over, instead of the guest seeing an I/O error and crashing. Without CA, a brief storage failover can crash or corrupt your migrated VM.

The command warns you that CA is only for Hyper-V/SQL over SMB3. Answer `y`, because that is exactly this use case.

```
vserver cifs share create -vserver svm0 -share-name netapp_shift -path /nfs_ds04/netapp_shift -share-properties oplocks,browsable,changenotify,show-previous-versions,continuously-available
```

### 2e. Verify

```
volume qtree show -vserver svm0 -volume nfs_ds04 -qtree netapp_shift -fields security-style
vserver cifs share show -vserver svm0 -share-name netapp_shift
```

Qtree style `ntfs`, and `continuously-available` present in the share property list.

![ONTAP System Manager showing svm0 with both NFS and SMB/CIFS enabled. Both have to be healthy on this one SVM at once, NFS in for the source and SMB out for the destination.](images/2-svm-protocols.jpg)

![The nfs_ds04 NFS datastore in vCenter, the single ONTAP volume that holds both the source VMDKs and, through the netapp_shift qtree, the converted VHDX.](images/2a-nfs-datastore.jpg)

![Creating the netapp_shift qtree with NTFS security style inside the nfs_ds04 volume. NTFS style is required so the converted VHDX carries the Windows ACLs Hyper-V expects.](images/2a-qtree-create.jpg)

![Disabling SMB export-policy enforcement on the SVM at advanced privilege.](images/2b-export-policy.jpg)

![Creating the continuously-available netapp_shift share. The warning that CA is only for Hyper-V/SQL over SMB3 is expected, since that is precisely the use case.](images/2c-share-create.jpg)

![vserver cifs share show confirming continuously-available is in the share properties. This is the property Hyper-V requires for a VHDX over SMB3.](images/2d-share-show.jpg)

---

## Phase 3: Confirm the CIFS domain join

```
vserver cifs check -vserver svm0
```

DC status must read up, not "no server available", with a real DC IP and a response time. If the join is not there or it failed, do a clean re-join now that Phase 1 DNS is in place:

```
vserver cifs create -vserver svm0 -cifs-server SVM0 -domain humbledgeeks.com -ou "OU=Computers,OU=HG_Accounts"
```

Point the OU at where your computer accounts actually live rather than the default `CN=Computers`, and supply an AD account with rights to create computer objects there. If a re-join reports a duplicate stale-record error, clear it first at advanced privilege with `vserver cifs users-and-groups remove-stale-records -vserver svm0`, then re-run.

Then confirm the SPN registered, on a DC:

```
setspn -L SVM0
```

Expect `cifs/svm0.humbledgeeks.com`. Hold onto that, because Phase 6 needs it.

![The clean CIFS re-join once Phase 1 DNS is in place, pointing the OU at where computer accounts actually live. Run this only after the PTR and A records exist.](images/3-cifs-create.jpg)

![vserver cifs check reporting the DC up with a real IP and a low response time. A "no server available" here means DNS or the join is still broken.](images/3-cifs-check.jpg)

![setspn -L SVM0 listing the registered cifs SPN. This is what the Hyper-V host's Kerberos delegation in Phase 6 has to be allowed to delegate to.](images/3-setspn.jpg)

---

## Phase 4: Source datastore and test VM

Two things have to be true before you open the Shift UI. The VM's disks have to sit on the ONTAP NFS datastore that carries the `netapp_shift` qtree so the clone stays inside one volume, and the guest has to be a clean candidate for a first run.

1. In vCenter, confirm `nfs_ds04` is mounted as NFS v3, not 4.1. Check with `esxcli storage nfs list` on the host.
2. Storage vMotion the test VM onto `nfs_ds04` so its VMDKs and the qtree share one volume.
3. Confirm VMware Tools is running in the guest. Shift uses it during prepareVM.

On test VM selection, take my advice rather than my example. Use a plain Windows Server guest with no Virtualization Based Security, no BitLocker and no vTPM for your first run. A VBS guest carries a vTPM whose sealed state does not survive a cross-hypervisor conversion, which can send the converted VM straight into BitLocker recovery. Prove the mechanism clean first, then go test the hard cases deliberately.

I did not follow my own advice here, and I get into that honestly in Phase 12f.

![Storage vMotion of the test VM onto nfs_ds04 so its VMDKs and the netapp_shift qtree share one ONTAP volume, the precondition for the copy-less clone.](images/4-storage-vmotion.jpg)

![The vSphere Guest OS line reading "Virtualization Based Security, Enable." For a first clean run, pick a guest without it.](images/4-vbs-check.jpg)

---

## Phase 5: The Hyper-V host

`dc3-hst-hyperv` is a domain-joined Windows host that will run the migrated VMs. On my build it is itself a VM on ESXi, which means two ESXi-side settings have to be right first or the Hyper-V role misbehaves in ways that look like Windows problems.

[Nested virtualization](https://learn.microsoft.com/en-us/windows-server/virtualization/hyper-v/nested-virtualization) has to be exposed to the guest, or the role installs but cannot start VMs. And the ESXi port group behind this VM's vNIC needs Promiscuous Mode, Forged Transmits, and MAC Address Changes set to Accept, or migrated guests boot with no network. That second one comes back to bite in Phase 13, so remember it.

With the ESXi side sorted:

```
Install-WindowsFeature -Name Hyper-V -IncludeManagementTools -Restart
```

Confirm after the reboot:

```
Get-Service vmms
Get-WindowsFeature -Name Hyper-V
Get-ComputerInfo -Property "HyperV*"
```

You want `vmms` Running, Hyper-V Installed, and the SLAT and firmware-virtualization lines True.

![Install-WindowsFeature failing with "the processor does not have required virtualization capabilities." On a nested host this is the tell that nested virtualization is not yet exposed on the ESXi VM.](images/5-prereq-fail.jpg)

![Enabling "Expose hardware assisted virtualization to the guest OS" on the ESXi VM.](images/5-nested-virt.jpg)

![After the reboot: vmms Running and the Hyper-V feature Installed.](images/5-confirm-role.jpg)

### 5a. The virtual switch, which is worth slowing down for

Shift places the migrated VM on a Hyper-V virtual switch, and the Blueprint's network mapping points the source VM's port group at that switch. If the switch binds to the wrong network the VM converts perfectly and boots completely isolated. So the switch is not a formality. It decides whether your migrated VM is reachable at all.

The rule is that the External virtual switch must bind to a host NIC that can actually reach every network your migrated workloads live on. Pick the NIC deliberately.

```
Get-NetAdapter
New-VMSwitch -Name "External" -NetAdapterName "Ethernet0" -AllowManagementOS $true
Get-VMSwitch
```

`-AllowManagementOS $true` keeps the host reachable through the switch after the NIC re-binds. Creating the switch briefly drops that NIC, and a remote session will reconnect after a few seconds of mild panic.

The part that bites people is VLANs. Every VLAN your source VMware VMs live on has to be carried all the way down to the connection the External switch binds to. The migrated guest sends the same tagged traffic it did under VMware, and if that VLAN is not present on the wire the VM boots onto nothing.

How you deliver those VLANs depends on whether the Hyper-V host is nested or physical. On a nested host like mine, "the wire" is the ESXi port group behind the uplink vNIC, so you set that port group to VLAN 4095 (VGT, trunk-all) to let every tag pass straight through, then tag the guest's own vNIC inside Hyper-V. ESXi hands the frames up untouched and Hyper-V does the tagging. On a physical host there is no ESXi port group in the path, so the physical switch port has to be an 802.1Q trunk carrying every workload VLAN, and on the Hyper-V side you either tag each VM's vNIC with [Set-VMNetworkAdapterVlan](https://learn.microsoft.com/en-us/powershell/module/hyper-v/set-vmnetworkadaptervlan) or build a separate External switch per network and map each one in the Blueprint.

Either way the principle is identical. The trunk feeding the External switch must carry every VLAN the migrated VMs need. If a VLAN is not on that trunk, no amount of Hyper-V configuration will save you.

Two more design notes to carry into production. External is the only supported switch type for Shift. And on a single-NIC host the management OS and VM traffic share that one adapter, which is fine for a lab, but on bare metal you want management split from VM and migration traffic onto separate NICs so a switch rebind or heavy guest traffic cannot take out host management.

![Creating the External virtual switch bound to the correct host NIC, then confirming it. -AllowManagementOS keeps the host reachable after the NIC re-binds.](images/5a-vswitch.jpg)

### 5b. Nested only: port group security

If the Hyper-V host is a VM on ESXi, the ESXi port group backing the switch's uplink NIC must have Promiscuous Mode, Forged Transmits, and MAC Address Changes all set to Accept. The migrated guest's MAC differs from the ESXi vNIC's MAC, and without these ESXi silently drops its frames. [William Lam explained why](https://williamlam.com/2013/11/why-is-promiscuous-mode-forged.html) better than I can. This is a vCenter edit, separate from the Hyper-V switch, and bare metal does not need it.

---

## Phase 6: Kerberos constrained delegation

The Hyper-V host has to be trusted to delegate to the CIFS server's SPN, or it gets access-denied trying to read the VHDX off the share. Run this on a DC as Domain Admin, and set the attribute directly against the SPNs `setspn` showed you, which is more reliable than the SMB helper cmdlet.

```
Set-ADComputer dc3-hst-hyperv -Add @{'msDS-AllowedToDelegateTo'=@('cifs/svm0.humbledgeeks.com','cifs/SVM0')}
Get-ADComputer dc3-hst-hyperv | Set-ADAccountControl -TrustedToAuthForDelegation $true
```

Verify:

```
Get-ADComputer dc3-hst-hyperv -Properties msDS-AllowedToDelegateTo | Select-Object -ExpandProperty msDS-AllowedToDelegateTo
Get-ADComputer dc3-hst-hyperv -Properties TrustedToAuthForDelegation | Select-Object TrustedToAuthForDelegation
```

Both cifs SPNs listed, `TrustedToAuthForDelegation` True.

Then reboot the Hyper-V host, because delegation only applies to a fresh Kerberos ticket. This is not optional, and skipping it produces access-denied errors that look like a config mistake somewhere else entirely.

![Setting msDS-AllowedToDelegateTo to both cifs SPNs and TrustedToAuthForDelegation on the Hyper-V computer object.](images/6-set-delegation.jpg)

![Verifying msDS-AllowedToDelegateTo lists both cifs/svm0.humbledgeeks.com and cifs/SVM0. Both forms are needed.](images/6-verify-delegation.jpg)

![Verifying TrustedToAuthForDelegation is True. A reboot is required afterward so a fresh Kerberos ticket picks up the delegation.](images/6-verify-trustedauth.jpg)

![The Enable-SmbDelegation helper cmdlet erroring out, which is why I set the msDS-AllowedToDelegateTo attribute directly instead.](images/6-smbdelegation-fail.jpg)

---

## Phase 7: Two validation gates

Run both of these before you install Shift. They exercise different code paths, and passing one does not imply the other. 7a proves the plumbing works under your own login, and 7b proves it works under the machine's delegated Kerberos ticket, which is the path Shift actually uses.

### 7a. User-context SMB

On the Hyper-V host:

```
Clear-DnsClientCache
nslookup svm0.humbledgeeks.com
Test-Path \\SVM0\netapp_shift
```

nslookup returns .133 and .134, and `Test-Path` returns True. That confirms name resolution, the share, its ACL, and basic SMB reachability under your user token. If you tested before the A record existed, `Clear-DnsClientCache` is mandatory, otherwise you are reading a cached negative result and chasing a ghost.

![Before the SMB A record exists: Test-Path returns False and nslookup of SVM0 reports a non-existent domain, the expected failure that Phase 1b fixes.](images/7-predns-fail.jpg)

![Gate 7a after the fix: nslookup resolves SVM0 to the data LIFs and Test-Path returns True.](images/7a-test-path-success.jpg)

### 7b. Machine-delegated SMB

In Hyper-V Manager, create a throwaway VM with its VHDX on `\\SVM0\netapp_shift`, and power it on.

This is the real gate. 7a used your user token, while 7b uses the machine account's delegated Kerberos ticket, which is exactly the credential Shift presents when it drives the migration. A VHDX that powers on here proves Phase 6 actually worked. Do not skip it because 7a passed. If it fails with access-denied after a reboot, run `klist -li 0x3e7 purge` on the host and retry once.

![Writing a file to the share and removing it, confirming read/write access to the qtree over SMB3 end to end.](images/7b-write-test.jpg)

---

## Phase 8: Installing the Shift Toolkit

### 8a. Build the Shift host

`dc3-jmp-shift` is Windows Server 2019/2022/2025 with 4 vCPU, 8 GB RAM, a 100 GB disk, domain-joined, standalone role. Eval media is fine and avoids burning an activation.

Mine sits on an isolated jump subnet, so reachability is the thing that bites. Confirm all four of these before installing, because a blocked port fails later at the add-site step rather than at install:

```
Test-NetConnection dc3-stg-a300.humbledgeeks.com -Port 443    # ONTAP REST
Test-NetConnection dc3-hst-mgmt1.humbledgeeks.com -Port 443   # vCenter
Test-NetConnection dc3-hst-hyperv.humbledgeeks.com -Port 5985 # Hyper-V WinRM
Test-NetConnection dc3-srv-core01.humbledgeeks.com -Port 389  # AD / LDAP
```

All four True. WinRM on 5985 is the one most often blocked, and it is the one that stops Shift driving Hyper-V at all.

### 8b. Get the installer

From NetApp Support, go to Tools & Security, then NetApp Shift Toolkit, then Download. I used 8.0P2. Two packages matter. The offline installer (~1.56 GB) bundles all dependencies and needs no internet, which is what you want for isolated hosts, while the online installer (~238 MB) downloads dependencies during install.

Ignore the rest. The RedHat OpenShift MTV Bundle targets KVM/OpenShift rather than Hyper-V, the AI Chatbot Binaries are an optional local assistant, and the Update Package is for upgrading an existing install.

The installer pulls down MongoDB, Java OpenJDK, PowerShell 7, and the NetApp.ONTAP, VMware.PowerCLI and PolicyFileEditor modules.

![The NetApp Support download page. Offline installer for isolated hosts, online where the host has internet during install.](images/8b-download.jpg)

![The dependency set the installer lays down: MongoDB, OpenJDK, PowerShell 7, and the NetApp.ONTAP, VMware.PowerCLI and PolicyFileEditor modules.](images/8b-dependencies.jpg)

### 8c. Use the batch installer, not the GUI

This one cost me time, so let me save you some. The interactive GUI setup can fail on a "PowerShell package verification failed" step and roll back with no visible reason. No actionable error, no log pointer, just failure. The batch installer runs silent, installs every dependency, polls the NetAppShift service for up to 25 minutes, and prints either SUCCESS with the access URL or FAILED with the last 10 log entries to the console, which is the diagnostic you actually want.

From an elevated prompt in the extracted folder:

```
cd <extracted_installer_folder>
.\install_shift_online.bat
```

The offline package has its own equivalent batch file in the same place, so run `Get-ChildItem` to confirm the name. Install log if you need it is at `%TEMP%\shift\shift_installer_logs.log`.

![The GUI installer failing on "PowerShell package verification failed", the opaque failure that makes the GUI path unreliable.](images/8c-gui-fail.jpg)

![The GUI setup rolling back with "Installation Failed, one or more components did not install." No actionable reason given, which is the whole problem.](images/8c-gui-fail2.jpg)

![The batch installer running silently. It installs every dependency, polls the service, and prints a real result to the console.](images/8c-batch-running.jpg)

### 8d. Installer screens

Two are worth calling out. On SSL Certificate, leave "Use the pre-installed SSL certificate" for a POC. It is self-signed, so your browser will warn on first load, and production uploads a real cert to `<shift_directory>\storage\certs`. On Completing, leave "Launch NetAppShift Service" checked, since that starts the backend the web UI depends on.

![The Ready to Install summary.](images/8d-ready.jpg)

![Accepting the Adoptium OpenJDK license. OpenJDK is one of the runtime dependencies.](images/8d-license.jpg)

![Choosing the install destination. The default under Program Files is fine for a POC.](images/8d-destination.jpg)

![The Service Configuration screen, where the NetAppShift service binds to the Shift host IP and FQDN, the address the web UI answers on.](images/8d-service-config.jpg)

![The SSL Certificate screen. Keep the pre-installed self-signed cert for a POC.](images/8d-ssl-cert.jpg)

![Completing the wizard with "Launch NetAppShift Service" checked.](images/8d-completing.jpg)

### 8e. Get into the UI

```
https://dc3-jmp-shift.humbledgeeks.com:3001
```

Self-signed cert, so accept the browser warning, and give the service a moment to come up before the page loads.

---

## Phase 9: The migration workflow

Everything from here happens in the Shift web UI on port 3001.

A note on the documentation. This is where NetApp's Lab-on-Demand guide begins, but the LOD runs against a canned demo with a pre-built `vc1.demo.netapp.com` and `cluster1`, and it mostly shows you where to click. What follows runs against the real environment I built in Phases 1 through 8, and tries to explain what each field actually does and where a wrong value bites you silently.

First login is `admin` / `admin`, and Shift forces a password change immediately, so the default credentials get you in exactly once.

![First login to the Shift UI on port 3001, after accepting the self-signed certificate warning.](images/8e-login.jpg)

![The mandatory password change on first sign-in. You cannot reach the dashboard until you do it.](images/8e-password-change.jpg)

Accept the EULA to land on the dashboard. The top nav, Discover then Resource Groups then Blueprints then Job Monitoring, is the entire Shift workflow in order.

![Accepting the Shift Toolkit EULA, which unlocks the dashboard and the Add Site button.](images/8e-eula.jpg)

### 9a. Add Sites

A "site" in Shift is a hypervisor paired with its storage. You create exactly two, one Source (VMware) and one Destination (Hyper-V), and each is built through the same four-step wizard covering Site Type, Site Details, Hypervisor Details and Storage Details. You run that wizard start to finish twice.

Step 1 is Site Type, Source or Destination. It comes first because it changes every screen after it. Pick Source now.

![Add Site step 1: the Source / Destination choice that drives the rest of the wizard.](images/9-site-type.jpg)

Step 2 is Source Site Details. Site Name `DC3-VMware-Source`, Hypervisor VMware, Site Location On Prem, Connector `default-connector`. The name is only a label you select later in the Resource Group and Blueprint, so name it for the site, meaning your source vCenter, not for any single VM. Leave the connector alone unless you have deployed a remote connector appliance, which for an on-prem POC you have not.

![Source Site Details: a descriptive site name, Hypervisor VMware, On Prem, default connector.](images/9-source-site-details.jpg)

Step 3 is Source Hypervisor (vCenter) Details. Endpoint `dc3-hst-mgmt1.humbledgeeks.com`, username `Administrator@vsphere.local`, the password, and tick Accept self-signed certificates, because a lab vCenter almost always presents one and without that box the connection is simply refused. This credential is how Shift enumerates every source VM, its disks, and importantly the networks and port groups those VMs use. A mistyped FQDN here is the number-one reason a site saves fine but discovery comes back empty.

![The vCenter endpoint and credentials with Accept self-signed certificates checked. This login is how Shift reads the source VMs, their disks, and their networks.](images/9-source-hypervisor.jpg)

Step 4 is Source Storage Details. Storage Endpoint `dc3-stg-a300.humbledgeeks.com`, username `admin`, the ONTAP password, Accept self-signed certificates, then Create Site.

This is the step the LOD shows but never explains, and it is the most important one in the whole wizard. Shift talks to ONTAP directly, separately from vCenter, because the FlexClone happens on the array rather than through the hypervisor. Source and destination will both point at this same A300 and the same volume. That shared array is the entire reason the clone is copy-less, and it is the thing a vCenter-only migration tool structurally cannot do.

![The A300 management endpoint with ONTAP admin credentials. Shift drives the array directly here.](images/9-source-storage.jpg)

On Create Site, Shift shows a "Source Site registered. Discovery Initiated!" toast and immediately runs a discovery, enumerating datastores, VMs and their metadata, and auto-detecting the networks and port groups the VMs sit on. Those detected port groups become the source side of the network mapping you do later in the Blueprint, so you never type them by hand.

Now run the wizard again and choose Destination. Site Details: name `DC3-HyperV-Dest`, Hypervisor Hyper-V, On Prem, default connector. KVM also appears here as a destination, but it is a different target and out of scope for this post.

![Destination Site Details for the Hyper-V site.](images/9-dest-site-details.jpg)

Destination Hypervisor Details is the one screen that genuinely differs. First the deployment type, Standalone for a single host as on my build, or Failover Cluster / SCVMM for clustered Hyper-V. Then the endpoint, reached over WinRM 5985, and the Hypervisor Username as the bare account name (`admin.allen`), not a UPN and not domain-qualified.

That bare-name requirement is a genuine trap. The wrong form does not raise a clear error. It just fails WinRM auth, and the site never discovers.

Storage Details then points at the same A300 with the same credentials, then Create Site.

![Destination Hypervisor Details: Standalone selected, the WinRM endpoint, and the bare-username field. The wrong username form here is a silent WinRM failure.](images/9-dest-hypervisor.jpg)

With both sites created, the Sites list must show a healthy green Discovery Status on each, with the datastore and VM count populated. The destination legitimately shows no storage of its own, because it clones on the shared array, so an empty destination-storage column is expected rather than a gap.

What you must not accept is a blank or dashed Discovery Status. That means Shift saved your credentials but never actually reached the endpoint, and every later step will fail in confusing ways until you fix it.

![Both sites at a healthy green Discovery Status with datastores and VMs enumerated.](images/9-discovery.jpg)

---

## Phase 10: The Resource Group

The Resource Group is built from the source site. It names the VMs to migrate and maps their source datastore to the destination qtree.

This is also where the destination-storage question answers itself. The Hyper-V destination showed no storage of its own on the Discover page, and here the qtree is offered on the mapping screen, pulled from the shared array. If the qtree shows up here, storage was never a blocker.

Start with Resource Groups, then Create New Resource Group, then select `DC3-VMware-Source` and click Create.

![Starting a Resource Group by first selecting the source site. The group is always built from the source side.](images/10-new-rg-source-site.jpg)

### 10a. Resource Group Details

Name it `Migration-PHASE0`, for the wave. Associated Site and vCenter are read-only and inherited. Destination Site is `DC3-HyperV-Dest`. For Workflow, choose Clone based Migration (NetApp ONTAP NFS/CIFS). The other choice is Clone based Conversion, which does disk-format only, while Migration does end to end. For a VM move you want Migration.

![Resource Group Details: naming the group for the wave and choosing Clone based Migration, which does the end-to-end move rather than a disk-only conversion.](images/10a-rg-details.jpg)

### 10b. Select Virtual Machines

Select datastore `nfs_ds04`, since only VMs on the chosen ONTAP datastore appear, then move the test VM to Selected VMs.

Two checks before you pick, both of which cost a full rebuild if you miss them. The first is discovery freshness, because this list is only as current as the last source discovery. If you Storage vMotioned the VM onto `nfs_ds04` recently and did not re-discover, the VM will not appear and you will pick the wrong one. Re-discover first under Discover, using the three dots on the source site, then Discover Site.

The second is VBS. Open the VM in vSphere and read the Summary Guest OS line. If it reads "Virtualization Based Security, Enable," stop. That guest carries a vTPM and Secure Boot, the vTPM sealed state does not survive conversion, and that risks BitLocker recovery on first boot while adding Secure Boot and Gen2 firmware as extra variables on a run that should have none.

![Selecting the test VM from the nfs_ds04 datastore. Only VMs on the chosen ONTAP datastore appear, and the list is only as fresh as the last discovery.](images/10b-select-vms.jpg)

### 10c. Destination Details

Destination Hypervisor is `dc3-hst-hyperv.humbledgeeks.com`, ONTAP Volume is `nfs_ds04` and auto-fills, and the Datastore to Qtree Mapping sends source `nfs_ds04` to destination qtree `netapp_shift`. Choose a Preferred LIF from the SMB data LIFs.

This is the screen that confirms storage end to end. The qtree being offered here is the proof that the shared-array model works.

![Mapping source nfs_ds04 to the destination netapp_shift qtree. The qtree being offered here is the proof the shared-array storage model works end to end.](images/10c-qtree-mapping.jpg)

### 10d. Boot order and delay

With one VM, leave Boot Order 3 and Boot Delay 0. Order and delay only matter when a group powers on several VMs together, where 1 is first, 3 is default and 5 is last. Then Create.

![Boot order and delay. With a single VM the defaults are fine.](images/10d-boot-order.jpg)

![The Resource Group created and listed with Workflow Migration. An unexecuted group can be deleted and rebuilt from its three-dots menu if the wrong VM or datastore went in.](images/10-rg-created.jpg)

Next is the Blueprint, and creating the Blueprint auto-starts prepareVM. Before that can succeed, the CredSSP and WinRM trust in Phase 11 has to be in place, or the Blueprint fails opening a session to the Hyper-V host.

---

## Phase 11: CredSSP and WinRM

I want to flag this section specifically, because it is a correction to my own work.

Phase 6 documented constrained delegation plus a reboot, and I thought that was the delegation story. It is not. It covers the machine-context SMB path, which is exactly what gate 7b tests, and 7b passed. It does not cover the path the Blueprint uses.

When the Blueprint runs prepareVM, Shift opens a PowerShell Remoting session to the Hyper-V host using CredSSP, and that is a separate trust that has to be configured on both hosts. Miss it and the wizard fails with:

```
Establishing session with host via CredSSP Authentication not successful
```

The fix has two sides and you need both. Run these on Windows PowerShell 5.1 rather than 7, because CredSSP setup and `Get-WSManCredSSP` behave differently across versions and 5.1 is the reliable path.

### 11a. Hyper-V host (server side, receives credentials)

```
Enable-PSRemoting -Force
Enable-WSManCredSSP -Role Server -Force
Set-Service -Name WinRM -StartupType Automatic
Start-Service -Name WinRM
Enable-NetFirewallRule -DisplayGroup "Windows Remote Management"
```

Verify with `Get-WSManCredSSP` and `Test-WSMan localhost`.

![The Hyper-V host enabling CredSSP as the credential receiver, with Get-WSManCredSSP confirming it accepts credentials from a remote client.](images/11a-host-server-side.jpg)

### 11b. Shift host (client side, delegates fresh credentials)

This is the half that is easy to miss. The Shift host must be allowed to delegate fresh credentials to the Hyper-V host over WSMAN, including the NTLM-only case.

```
$HyperVHostFQDN = "dc3-hst-hyperv.humbledgeeks.com"
$HyperVHostShortName = "dc3-hst-hyperv"
$PolicyPath = "HKLM:\SOFTWARE\Policies\Microsoft\Windows\CredentialsDelegation"
$PolicyServersPath = "$PolicyPath\AllowFreshCredentialsWhenNTLMOnly"
New-Item -Path $PolicyPath -Force | Out-Null
New-Item -Path $PolicyServersPath -Force | Out-Null
New-ItemProperty -Path $PolicyPath -Name "AllowFreshCredentialsWhenNTLMOnly" `
  -PropertyType DWord -Value 1 -Force | Out-Null
New-ItemProperty -Path $PolicyServersPath -Name "1" `
  -PropertyType String -Value "WSMAN/$HyperVHostFQDN" -Force | Out-Null
New-ItemProperty -Path $PolicyServersPath -Name "2" `
  -PropertyType String -Value "WSMAN/$HyperVHostShortName" -Force | Out-Null
Enable-WSManCredSSP -Role Client -DelegateComputer $HyperVHostFQDN -Force
Enable-WSManCredSSP -Role Client -DelegateComputer $HyperVHostShortName -Force
gpupdate /force
Restart-Service WinRM
```

Verify with `Get-WSManCredSSP`, where both names should appear as delegation targets, and `Get-Item WSMan:\localhost\Client\TrustedHosts`.

![The Shift host writing the AllowFreshCredentialsWhenNTLMOnly delegation keys and enabling the CredSSP client role, the half that is easy to miss.](images/11b-shift-client-side.jpg)

Those registry keys are the same setting as the Local Group Policy item under Administrative Templates, System, Credentials Delegation, "Allow delegating fresh credentials with NTLM-only server authentication." Set it either way. I used the registry because it scripts cleanly.

![The same setting in Local Group Policy, for anyone who would rather click than script.](images/11b-gpedit-credssp.jpg)

One more honest note. My first draft of this phase, worked out with an AI assistant, configured only the server role on the Hyper-V host. That is half the fix, and it looks complete right up until it isn't. CredSSP still fails without the client-side delegation keys and client role on the Shift host. It is a good reminder that a confident answer and a correct answer are different things.

### 11c. Prove the session before you re-run the wizard

```
$HyperVHost = "dc3-hst-hyperv.humbledgeeks.com"
Resolve-DnsName $HyperVHost
Test-NetConnection $HyperVHost -Port 5985
$Credential = Get-Credential
Enter-PSSession -ComputerName $HyperVHost -Authentication CredSSP -Credential $Credential
```

When CredSSP works end to end the prompt changes to `[dc3-hst-hyperv.humbledgeeks.com]`, and that is your green light.

![A successful CredSSP session from the Shift host to the Hyper-V host. The prompt changing to the Hyper-V FQDN proves the trust works before you re-run the wizard.](images/11c-credssp-session-ok.jpg)

And yes, DNS again. The Hyper-V host's A record and its PTR must both exist, same rule as the SVM in Phase 1.

![The Hyper-V host's A record with "Update associated PTR" checked. Forward and reverse both have to exist.](images/11c-hyperv-a-record.jpg)

---

## Phase 12: The Blueprint

Go to Blueprints, then Create New Blueprint, then Create new blueprint. The other option imports a Migration Toolkit for Virtualization plan, which is not what I am doing here.

![Starting a new Blueprint.](images/12-create-blueprint-menu.jpg)

The wizard has five steps: Plan and Site Details, Select Resource Groups, Set Execution Order, Set VM Details, and Schedule.

### 12a. Plan and Site Details

Blueprint Name `Migrate-VM`. Resource Mapping ties source site and vCenter to destination site and Hyper-V host. Then Cluster and Host Mapping, where you map source cluster `h610c` to destination host `DC3-HST-HYPERV` and click Add so it lands in the table. It is easy to fill in the fields, forget to click Add, and then wonder why the next step is unhappy.

![Plan and Site Details: mapping source vCenter to destination Hyper-V and adding the cluster-to-host mapping so it lands in the table.](images/12a-plan-site-details.jpg)

### 12b. Select Resource Groups

Move `Migration-PHASE0` to the Selected side.

![Moving the resource group into the Blueprint's selected side.](images/12b-select-resource-groups.jpg)

### 12c. Set Execution Order

Leave execution order at the default 3. On the Network Mapping Target tab, map the source network to destination External, then click Add. External is the only supported destination switch type. Datastore Mapping confirms `nfs_ds04` to volume `nfs_ds04`, qtree `netapp_shift`.

![Execution order plus the network mapping and the datastore-to-qtree mapping.](images/12c-execution-order.jpg)

### 12d. Set VM Details

Service Account needs a Windows account with local admin on the guest and an existing profile. IP Config set to Retain IP reapplies the source static IP after conversion. The per-VM row carries Power On, Boot Order, Remove VMware Tools, and the Gen selector.

Read the Gen selector carefully before you pick. Gen 1 is BIOS and Gen 2 is UEFI with Secure Boot, and the generation has to match the source VM's firmware. A BIOS source created as Gen 2, or a UEFI source created as Gen 1, will not boot. For a VBS or Secure Boot source this is Gen 2, and the vTPM state does not survive the conversion, so a BitLocker-bound guest can land in recovery on first boot.

![Per-VM details: service account, IP handling, and the Gen selector. Gen must match the source firmware or the VM will not boot.](images/12d-set-vm-details.jpg)

### 12e. Schedule and create

Leave Schedule unchecked to run on demand. "Verify the migrated VMs" is optional and runs a post-migration check. Then Create Blueprint.

![The Schedule step. Left unchecked, the Blueprint runs on demand.](images/12e-schedule.jpg)

On creation, prepareVM starts automatically. It uses `Invoke-VMScript` to strip VMware Tools and back up the guest network config. Watch it on the Blueprints list, where status moves from Preparevm In Progress to Preparevm Complete, and Compliance should read Healthy with all Source Checks green.

![The Blueprint at Preparevm Complete with Compliance Healthy.](images/12e-preparevm-complete.jpg)

![The Compliance tab with all source checks green, the gate that says the source VM is ready to migrate.](images/12e-compliance-checks.jpg)

### 12f. Migrate, and the five minutes

Three-dots menu on the Blueprint, then Migrate.

Shift checks whether the prepared VM is still powered on. Mine was, so it flagged "Following VM(s) are not powered off," and Continue lets Shift gracefully shut the source down before it converts. That is the cutover moment.

![Launching Migrate from the Blueprint's three-dots menu.](images/12f-migrate-menu.jpg)

![Shift catching that the prepared VM is still powered on. Continue lets it gracefully shut the source down before converting.](images/12f-migrate-confirm-poweroff.jpg)

Then the Migrate Steps run, and this is the part I wanted to see: snapshot check, delete existing snapshots, source VM snapshot, volume snapshot, clean target, convert VMDK to VHDX, register VMs, power on in target, register networks, and trigger config scripts.

All green. The long pole was config scripts at roughly 3 minutes 44 seconds. Everything else, including the actual conversion, was seconds to low tens of seconds.

That is the whole claim, and it held up. About five minutes start to finish, with the conversion itself barely registering on the clock, because FlexClone did not move any data. It just pointed at data that was already there.

![The Migrate job all green through config scripts. This proves the Shift workflow ran, not that the guest has a working network, which is Phase 13.](images/12f-migrate-steps-success.jpg)

Cutover confirmed on both sides. The source shows Powered Off in vSphere on `nfs_ds04`, and the same VM shows Running in Hyper-V Manager.

![vSphere confirming the source VM is powered off after cutover, while the same VM now runs on Hyper-V.](images/12f-source-poweredoff.jpg)

### The VBS confession

Remember Phase 4, where I told you to use a plain guest with no VBS?

My test VM was `dc3-jmp-box02`, a VBS-enabled Windows Server 2022 guest whose vSphere Summary Guest OS line reads "Virtualization Based Security, Enable." I migrated it knowingly, against my own written advice, because I wanted to know what happened.

The documented risk is BitLocker recovery on first boot from lost vTPM state. On this run that did not happen. The guest booted straight to the Windows desktop.

I want to be clear about how to read that, though. Treat it as one data point and not a guarantee. The vTPM sealed state genuinely does not survive the conversion, and a guest whose volumes are actually BitLocker-bound to that vTPM can absolutely still land in recovery. My VM got away with it and yours might not. For a clean first proof of the mechanism, a plain non-VBS guest is still the better choice.

![The source VM's VBS-enabled guest OS, migrated knowingly. On this run it booted clean under Hyper-V, which is a data point rather than a guarantee.](images/12f-vbs-guest-os.jpg)

Two more things before you call it done. Post-migration, non-OS disks come up offline by default, so inside the guest run `Set-StorageSetting -NewDiskPolicy OnlineAll`. And note the Test Migrate action in the same menu, which runs the whole flow into an isolated bubble without powering off the source. That is the right dry run when you want to prove the pipeline before committing a real cutover.

---

## Phase 13: The part the green checkmarks hid

Shift reported Success end to end. The VM converted, registered, and booted. And it could not reach a thing.

This is the most important phase in this post, and it is the one I would have skipped if I had stopped reading at "Success."

### 13a. The symptom

Right after migrate, the guest's adapter showed status OK and a 169.254 APIPA address. Once the Retain IP config script finished it took the correct static, 10.103.253.22/24 with gateway 10.103.253.1 and DNS on .20.12 and .20.11, confirmed with `ipconfig /all` in the guest.

The addressing was perfect. It still could not talk.

![Immediately after migrate the guest sits at a 169.254 APIPA address, an adapter bound to the switch but no working network yet.](images/13a-apipa.jpg)

![After the Retain IP config script runs, the guest holds the correct static IP, mask, gateway and DNS. The addressing is perfect. Whether traffic flows is the next test.](images/13a-ipconfig.jpg)

### 13b. The diagnosis, and why the ping output matters

From inside the guest:

```
ping 10.103.253.1
```

The reply is the entire story:

```
Reply from 10.103.253.22: Destination host unreachable.
```

Look at who replied. That came from the guest's own IP, not from the gateway. On a same-subnet target the guest ARPs directly for 10.103.253.1, gets no answer, and its own stack emits "Destination host unreachable." The "0% loss" line underneath is misleading, because those are local error messages rather than gateway replies.

This exact signature means ARP is not resolving, which is a Layer 2 problem rather than IP or firewall. It is worth learning to tell three cases apart on sight. A reply from your own IP saying "Destination host unreachable" means ARP failed, so Layer 2 or VLAN. "Request timed out" means frames left and nothing came back, so something upstream. A real reply from the gateway means you are fine.

![The gateway ping replying from the guest's own address with "Destination host unreachable", the signature of ARP not resolving.](images/13b-ping-fail-arp.jpg)

### 13c. Root cause: Hyper-V has no port groups

Here is the conceptual gap, and if you come from VMware it will get you exactly once. In VMware the VLAN lives on a port group and the VM attaches to it. Hyper-V has no such object, because a VM's VLAN tag is a property of that VM's own virtual network adapter.

A freshly migrated guest is untagged, so it inherits whatever VLAN the switch's uplink happens to deliver. Because my Hyper-V host is itself a VM on ESXi, the External switch's uplink is a vmxnet3 vNIC on an ESXi port group, and that port group was an access port on the management VLAN (VLAN 16). So my untagged guest sat on VLAN 16 while holding a VLAN 253 address. It ARPed for 10.103.253.1 out onto VLAN 16, nothing answered, and it was islanded.

Then there is the trap that wastes an hour. Hyper-V's Virtual Switch Manager has a VLAN ID box right there in the UI. It is for the management operating system, and its own help text says so: "This setting does not affect virtual machine networking." Setting the guest's VLAN there does nothing for the guest and can knock the host itself off the network.

![The Virtual Switch Manager VLAN box, which is for the management OS only. Its own help text says it does not affect VM networking, so this is not where the guest VLAN goes.](images/13c-vsm-vlan-trap.jpg)

### 13d. The fix

My host has one NIC shared by management and VM traffic, so the fix is to trunk it at ESXi and tag per vNIC in Hyper-V.

First, in vCenter, set the ESXi port group behind the Hyper-V host's uplink to VLAN 4095 (trunk / VGT), and set Promiscuous Mode, Forged Transmits, and MAC Address Changes all to Accept. Accept is required because the guest's synthetic `00:15:5D` MAC differs from the ESXi vNIC MAC, and without it ESXi drops the guest's frames.

A caution learned the hard way: flipping the port group to 4095 immediately drops host management if the host's management vNIC was riding that port group untagged on an access VLAN. Recover through the ESXi VM console, which does not depend on the guest network. On my build management came back once the port group was 4095, because it rides the trunk's native VLAN untagged. Confirm your trunk's native VLAN first, and if management does not return untagged, tag the management OS vNIC explicitly with `Set-VMNetworkAdapterVlan -ManagementOS -Access -VlanId 16`.

Then tag the guest's vNIC with its real VLAN, on the Hyper-V host:

```
Set-VMNetworkAdapterVlan -VMName dc3-jmp-box02 -Access -VlanId 253
Get-VMNetworkAdapterVlan -VMName dc3-jmp-box02
```

`Get` should read Access / 253. This is the Hyper-V equivalent of putting the VM on a VLAN-253 port group. You can also set it in the VM's Settings, Network Adapter, Advanced Features, but I used the cmdlet because it scripts cleanly across a migration wave.

### 13e. Verify it for real

From the guest, the gateway ping now replies from the gateway:

```
Reply from 10.103.253.1: bytes=32 ...
```

Then prove it properly. I RDP'd to the guest from a management host on a different subnet, and reaching the certificate-trust prompt is a strong proof, because getting that prompt means the client pulled the guest's certificate off the wire, which requires a completed TCP and TLS exchange across subnets. An islanded VM cannot present a certificate.

![RDP to the migrated guest reaching the certificate-trust prompt. Retrieving the certificate over the wire proves a full TCP/TLS round trip across subnets.](images/13e-rdp-reachable.jpg)

One production note. Putting host management on a trunk makes the host's own reachability depend on a tag being right, which is exactly why my host dropped mid-change. On bare metal, separate management from VM and migration traffic onto different NICs, give the VM NIC a port group that carries the workload VLANs, and leave management alone. The single-NIC trunk here is a lab-acceptable shortcut, not the production pattern.

---

## The pre-flight checklist

Every item here is something that, when missing, produces a failure that looks like a different problem. Run it before each migration wave.

- Reverse PTR records for the DCs. Required for the ONTAP GSSAPI join.
- Forward A record for the SMB server, pointed at the data LIFs. Not auto-created without dynamic DNS.
- CIFS server domain-joined, SPN registered.
- Source datastore mounted NFS v3, not 4.1.
- VMware Tools running in the source guest.
- Source VMDKs and destination qtree on the same volume and the same array. A FlexClone cannot span systems.
- Qtree [NTFS security style](https://docs.netapp.com/us-en/ontap/nfs-admin/configure-security-styles-qtrees-task.html).
- Share continuously-available, and SMB export-policy enforcement disabled on the SVM.
- Constrained delegation from the Hyper-V host to the CIFS SPN, plus `TrustedToAuthForDelegation`, plus a reboot. This covers the SMB path.
- [CredSSP and WinRM](https://learn.microsoft.com/en-us/windows/win32/winrm/multi-hop-support) on both hosts for the Blueprint's remoting session. Separate from the SMB delegation, and required before prepareVM will run.
- Virtual switch type External. Nested virt and port group security if the Hyper-V host is a VM on ESXi.
- Guest VLAN set on the VM's own vNIC, not the switch's management-OS VLAN box. On a nested host the ESXi port group behind the uplink must actually carry that VLAN and have Promiscuous Mode, Forged Transmits and MAC Address Changes on Accept.
- Blueprint Gen matches the source firmware. Gen 1 BIOS, Gen 2 UEFI/Secure Boot.
- Both validation gates pass before installing Shift.
- Install via the batch installer, not the GUI.
- Shift host reachability confirmed to vCenter (443), ONTAP (443), Hyper-V WinRM (5985) and AD (389) before install.

---

## What I would actually tell a customer

So is it five minutes? Yes, genuinely. The conversion is real, the FlexClone mechanism is the reason, and once you have watched a VM change hypervisors in seconds you understand why NetApp is comfortable making the claim.

But here is what I would say in the room, and it is not a pitch. The five minutes is the last five minutes. Everything ahead of it, meaning DNS, the domain join, the qtree, the CA share, two flavors of delegation, the virtual switch and the VLAN, is where the work lives. That is not a knock on Shift. It is Hyper-V over SMB3 being a real thing with real requirements. Budget days for the first environment, and know that the second one goes much faster because you have already learned it.

Do the first one on a plain guest with no VBS, no vTPM and no BitLocker, so you prove the mechanism with zero extra variables. I did the opposite and got lucky, and getting lucky is not a methodology.

Remember too that "Success" is not the finish line. My migration job was green end to end while the VM was islanded on the wrong VLAN. Add "guest pings its gateway and answers on the network" to your definition of done, because the tool's definition and yours are not the same thing. And use Test Migrate, which runs the whole pipeline into an isolated bubble without touching the source. There is no reason your first attempt has to be a real cutover.

Now the bigger point, and then I will let you go. I did not build this because I have soured on VMware. My last post was a fairly enthusiastic walkthrough of VCF 9.1 lifecycle management and I meant every word of it, and I earned a Broadcom Knighthood on that platform and I am proud of it.

I built this because my customers are asking real questions right now, and "I don't know, I've never done it" is not an answer I want to give. Some of them will stay on VMware and modernize, which is a good decision. Some will move workloads somewhere else, which can also be a good decision. A few will do both, because most real estates are not one thing.

Being a trusted advisor means knowing the doors, all of them, well enough to describe what is actually behind each one. Not the marketing version, but the version where you find out DNS PTR records will ruin your afternoon, and CredSSP needs both halves, and the migration will report Success while the VM sits on the wrong VLAN.

If you have NetApp arrays and your VMDKs are on NFS, you have an option that a lot of people in your position do not. It is worth knowing that before you need it.

Go pour another coffee. You earned it.

Allen / HumbledGeeks.com

---

## References

**NetApp**

- [NetApp Shift Toolkit overview](https://docs.netapp.com/us-en/netapp-solutions-virtualization/migration/shift-toolkit-overview.html)
- [Migrate VMs from VMware ESXi to Microsoft Hyper-V with the Shift Toolkit](https://docs.netapp.com/us-en/netapp-solutions-virtualization/migration/shift-toolkit-migrate-esxi2hyperv.html)
- [Configure the NetApp Shift Toolkit (UI)](https://docs.netapp.com/us-en/netapp-solutions-virtualization/migration/shift-toolkit-ui.html)
- [ONTAP FlexClone volumes](https://docs.netapp.com/us-en/ontap/volumes/flexclone-efficient-copies-concept.html)
- [Configure ONTAP for Microsoft Hyper-V and SQL Server over SMB](https://docs.netapp.com/us-en/ontap/smb-hyper-v-sql/configure-solutions-concept.html)
- [Continuously available share requirements for Hyper-V over SMB](https://docs.netapp.com/us-en/ontap/smb-hyper-v-sql/continuously-available-share-hyper-v-concept.html)
- [Create continuously available SMB shares](https://docs.netapp.com/us-en/ontap/smb-hyper-v-sql/create-continuously-available-shares-task.html)
- [Configure security styles on ONTAP NFS qtrees](https://docs.netapp.com/us-en/ontap/nfs-admin/configure-security-styles-qtrees-task.html)
- [TR-4172: Microsoft Hyper-V over SMB 3.0 with ONTAP best practices (PDF)](https://www.netapp.com/media/16334-tr-4172.pdf)

**Microsoft**

- [Nested virtualization for Hyper-V](https://learn.microsoft.com/en-us/windows-server/virtualization/hyper-v/nested-virtualization)
- [Create a virtual switch for Hyper-V virtual machines](https://learn.microsoft.com/en-us/windows-server/virtualization/hyper-v/get-started/create-a-virtual-switch-for-hyper-v-virtual-machines)
- [Set-VMNetworkAdapterVlan](https://learn.microsoft.com/en-us/powershell/module/hyper-v/set-vmnetworkadaptervlan)
- [Enable-WSManCredSSP](https://learn.microsoft.com/en-us/powershell/module/microsoft.wsman.management/enable-wsmancredssp)
- [Multi-hop support in WinRM (CredSSP)](https://learn.microsoft.com/en-us/windows/win32/winrm/multi-hop-support)
- [Troubleshoot CredSSP](https://learn.microsoft.com/en-us/previous-versions/azure/azure-local/manage/troubleshoot-credssp)

**VMware / Broadcom**

- [Forged transmits (vSphere networking security)](https://techdocs.broadcom.com/us/en/vmware-cis/vsphere/vsphere/7-0/vsphere-security/securing-vsphere-networking/securing-vsphere-standard-switches/forged-transmissions.html)
- [Why promiscuous mode and forged transmits are required for nested hypervisors (William Lam)](https://williamlam.com/2013/11/why-is-promiscuous-mode-forged.html)

<!-- DRAFT NOTES, remove before publishing
- TITLE: "Five Minutes to Hyper-V: Migrating VMware VMs with the NetApp Shift Toolkit"
  Alternates considered:
    * "There Is More Than One Door: Migrating VMware VMs to Hyper-V with NetApp Shift"
    * "I Migrated a VM from VMware to Hyper-V in 5 Minutes. Here Is Everything It Took First."

- STYLE PASS DONE 2026-07-30: full de-AI rewrite at Allen's request. All 86 em dashes
  removed from the body AND from image captions, one-sentence dramatic paragraphs
  folded into flowing prose, "Here is the thing" / colon-payoff constructions cut, and
  mid-paragraph bold emphasis stripped back to almost nothing. Technical content,
  commands, values and image paths were NOT changed. Keep this style on future edits.

- MISSING SCREENSHOTS: RESOLVED. The runbook references three images that do not exist
  in infra-automation/.../images/ -- 11-credssp-failure.jpg, 13d-esxi-4095-security.jpg,
  and 13d-guest-vlan-tag.jpg. Per Allen, the references were REMOVED rather than
  placeholdered. Those three steps are covered in prose and code blocks only. If the lab
  is ever recaptured, 13d (port group 4095 + Accept, and the Get-VMNetworkAdapterVlan
  output) is the payoff of the whole troubleshooting arc and would be worth adding back.

- BONUS IMAGE USED: 11b-gpedit-credssp.jpg was present in the source folder but not
  referenced by the runbook. Placed in 11b as the GPO alternative to the registry keys.

- IMAGE COUNT: 75 in netapp-shift/images/ (74 referenced by the runbook + the gpedit
  bonus). All copied from
  infra-automation/netapp/netapp-shift-vmware-to-hyperv/images/.

- REDACTION DECISION: DECIDED, NO REDACTION. Allen's call. Names and IPs stay VISIBLE
  (humbledgeeks.com, dc3-* FQDNs, 10.103.x, admin.allen), same as the VVF post (#2567)
  and NOT the VKS post (#2256) OCR-redaction treatment. Phase 13 only teaches if the real
  VLAN and IP values are legible. Body prose and screenshots are therefore consistent;
  do not scrub one without the other. CHECKED 2026-07-30: the five credential-entry
  screenshots (8e-password-change, 9-source-hypervisor, 9-source-storage,
  9-dest-hypervisor, 3-cifs-create) are all clean, fields masked or empty and ONTAP never
  echoed the password. The remaining ~70 have NOT been individually eyeballed.

- SERIES LINKS: lifecycle post 2595 (live slug) is linked in the opener. The Broadcom
  Knight post (2647) is deliberately NOT linked. It is still a draft on NDA hold, so the
  ?p=2647 URL would 404 for readers. The opener mentions the Knighthood in prose only.
  Add the link once 2647 publishes.

- WORDPRESS: pushed 2026-07-30 as NEW DRAFT, post ID 2727 (https://humbledgeeks.com/?p=2727).
  Pipeline: netapp-shift/build_wp_draft.py (uploads images, cache
  .wp-media-shift-map.json, emits _build-wp-draft.md) -> scripts/publish.py
  netapp-shift/_build-wp-draft.md --no-images --tags "..." -> vcf-license/postprocess_wp.py
  2727 --cache netapp-shift/.wp-media-shift-map.json --src /dev/null.
  Post-process reported 75/75 images canonical and 28 code blocks with 0 language attrs.
  TAG GOTCHA HIT AGAIN: publish.py ignored --tags and keyword-matched 23 tags including
  VSP. Trimmed via REST to 8: NetApp, Shift Toolkit, ONTAP, FlexClone, Hyper-V,
  Migration, Zero to VCAP, VMware.
  RE-PUSH REQUIRED after this style pass (rebuild + publish.py --post-id 2727 +
  postprocess). Re-check tags and featured image after any re-push, since publish.py
  resets featured_media to 0 every run.

- STILL TODO BEFORE PUBLISHING: set the featured image LAST; eyeball the remaining
  screenshots; optionally write a LinkedIn companion following blog-posts/*.linkedin.md.
-->
