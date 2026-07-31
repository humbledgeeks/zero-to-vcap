# LinkedIn post — NetApp Shift Toolkit (VMware to Hyper-V)

> READY TO POST. Post 2727 went LIVE 2026-07-30 and the URL below is the real one,
> confirmed against the WordPress API. Featured image is set (media 2734).
> Optionally swap the URL for a lnkd.in short link, as on the earlier posts.
>
> HOUSE STYLE: no em dashes (see CLAUDE.md). Also, per Allen: no mention of
> BitLocker, VBS or TPM anywhere. Keep the tone heartfelt and non-adversarial
> toward Broadcom. He is a Knight and the series is built on VCF.
>
> First two lines matter most, since LinkedIn truncates there. They are written to
> land the hook before the "see more" cut.

---

I migrated a VMware VM to Hyper-V in about five minutes.

The conversion itself took seconds.

I want to be careful about how I frame that, because it is not a shot at anyone. My last post was an enthusiastic walkthrough of VCF 9.1 lifecycle management, I have spent this whole Zero to VCAP series building on VCF, and I just earned my Broadcom Knighthood on the back of that lab. I stand behind all of it.

But not every customer is staying, and pretending otherwise does not help anybody.

Some of the people I work with are planning the 8.0 U3 to VCF 9.1 path and moving forward on VMware. Others are asking, seriously, "what else is out there?" A few are doing both. All three are reasonable, and that call belongs to the customer, not me. My job is narrower and honestly more useful: whichever door they walk through, they should go in with their eyes open and on a path that actually works. Which means doing the thing myself before I put my name on it.

So I built it.

The NetApp Shift Toolkit converts at the ONTAP volume level using FlexClone. The source VMDKs and the destination VHDX files live on the same ONTAP volume, and Shift clones and converts in place. No data crosses the network. Nothing is copied on disk. A move that would take hours completes in seconds because the bytes never move. They were already there. The source VM is never touched either, so the original sits powered off as your fallback, which beats restoring from backup and explaining the outage.

Now the honest parts, because a five minute number without context is just marketing.

This is not a universal tool. No ONTAP means no FlexClone and no Shift. Your VMDKs need to be on an NFSv3 datastore. And source and destination have to share one volume on one array, since a FlexClone cannot span systems.

The five minutes is also the last five minutes. Everything ahead of it is where the work lives: DNS records that fail in ways that look like anything except DNS, the ONTAP domain join, a continuously available SMB share, two flavors of delegation, and the virtual switch. Budget days for the first environment.

And "Success" is not the finish line. My migration job reported green end to end while the guest sat islanded on the wrong VLAN, perfectly addressed and unable to talk to anything. Working out why taught me more than the successful part did, so I left the whole failure in the post rather than editing it out.

If you have NetApp arrays and your VMDKs are on NFS, you may have an option a lot of people in your position do not. Worth knowing before you need it.

Full write-up on HumbledGeeks.com 👇
https://humbledgeeks.com/five-minutes-to-hyper-v-migrating-vmware-vms-with-the-netapp-shift-toolkit/

Step by step, with screenshots, including the parts that broke. Grab a coffee, it is a long one.

#NetApp #ONTAP #FlexClone #HyperV #VMware #Migration #Broadcom #VCF #ZeroToVCAP #VMUG #TeachToFish
NetApp · Microsoft · VMware User Group (VMUG)
