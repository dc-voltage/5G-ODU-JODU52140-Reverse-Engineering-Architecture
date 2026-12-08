"use strict";
"require view";
"require fs";
"require ui";

return view.extend({
	load: function() {
		return fs.exec("/usr/bin/odu_json").then(function(res) {
			try { return JSON.parse(res.stdout || "{}"); }
			catch (e) { return { error: "Parse error" }; }
		});
	},
	renderTable: function(title, rows) {
		var tbl = E("table", { "class": "table" });
		rows.forEach(function(r) {
			tbl.appendChild(E("tr", { "class": "tr" }, [
				E("td", { "class": "td left", "width": "33%" }, [ E("strong", {}, r[0]) ]),
				E("td", { "class": "td left" }, [ r[1] != null && r[1] !== "" ? String(r[1]) : "-" ])
			]));
		});
		return E("div", { "class": "cbi-section" }, [ E("h3", {}, title), tbl ]);
	},
	renderSmsTable: function(smsc, smsi) {
		var list = (smsi && smsi.sms_list) ? smsi.sms_list : [];
		var tbl = E("table", { "class": "table" }, [
			E("tr", { "class": "tr table-titles" }, [
				E("th", { "class": "th" }, _("From")),
				E("th", { "class": "th" }, _("Time")),
				E("th", { "class": "th" }, _("Message"))
			])
		]);
		if (list.length === 0) {
			tbl.appendChild(E("tr", { "class": "tr" }, [
				E("td", { "class": "td center", "colspan": "3" }, _("No SMS messages in inbox (SMSC: " + (smsc.center_number || "-") + ")"))
			]));
		} else {
			list.forEach(function(m) {
				tbl.appendChild(E("tr", { "class": "tr" }, [
					E("td", { "class": "td left" }, m.sender || m.phone_number || "-"),
					E("td", { "class": "td left" }, m.timestamp || m.date || "-"),
					E("td", { "class": "td left" }, m.content || m.message || "-")
				]));
			});
		}
		return E("div", { "class": "cbi-section" }, [
			E("h3", {}, _("SMS Inbox (SMSC: ") + (smsc.center_number || "-") + ")"),
			tbl
		]);
	},
	render: function(data) {
		var root = E("div", { "class": "cbi-map" }, [
			E("h2", {}, _("5G ODU Status (JODU52140)")),
			E("div", { "class": "cbi-map-descr" }, _("Live telemetry, RF Band/Cell Lock, Thermal, GPS, SMS & hidden features from 192.168.225.1"))
		]);
		if (data.error) {
			root.appendChild(E("div", { "class": "alert-message warning" }, data.error));
			return root;
		}
		var d = data.device || {}, c = data.cellular || {}, net = data.network || {},
		    cfg = data.cfg || {}, apn = data.apn || {}, n = data.connection || {},
		    u = data.util || {}, e = data.eth || {}, l = data.lan || {}, bt = data.bt || {},
		    fw = data.fw || {}, alg = data.alg || {}, ovpn = data.ovpn || {},
		    ipsec = data.ipsec || {}, eogre = data.eogre || {}, radvd = data.radvd || {},
		    tcpd = data.tcpd || {}, hlth = data.hlth || {},
		    smsc = data.smsc || {}, smsi = data.smsi || {}, ext = data.ext || {};
		var temps = ext.temps || {};
		var wan = (n.wanIPs && n.wanIPs[0]) ? n.wanIPs[0] : {};
		var up = u.sys_up_time ? Math.floor(u.sys_up_time / 3600) + "h " + Math.floor((u.sys_up_time % 3600) / 60) + "m" : "-";
		var eogreRule = (eogre.eogre_rules && eogre.eogre_rules[0]) ? eogre.eogre_rules[0] : {};
		var algOn = Object.keys(alg).filter(function(k) { return alg[k] === true; }).join(", ") || "All Disabled";

		root.appendChild(this.renderTable(_("5G Radio & Signal"), [
			["Operator / RRC / MIMO", (net.operator_name || "-") + " / " + (net.rrc_state || "-") + " / " + (net.mimo_mode || "-")],
			["Mode / Band / BW", (c.operatingMode || "-") + " / " + (c.band || "-") + " (" + (c.bandwidth || "-") + " MHz)"],
			["PCI / ARFCN", (c.physicalCellId || "-") + " / " + (c.arfcn || "-")],
			["RSRP / RSRQ / SINR", (c.rsrp || "-") + " dBm / " + (c.rsrq || "-") + " dB / " + (c.sinr || "-") + " dB"],
			["BLER / Signal / SIM", (c.bler || "-") + " / " + (c.signalStrength || "-") + " / " + (c.simStatus || "-")]
		]));
		root.appendChild(this.renderTable(_("RF Lock, HPUE, Thermals & GPS"), [
			["Network Mode / HPUE", (ext.mode_pref || "-") + " / HPUE Class 1.5: " + (ext.hpue === "1" ? "ON (+29 dBm)" : "OFF")],
			["5G Bands / LTE Bands", "NR5G: " + (ext.nr5g_band || "-") + " / LTE: " + (ext.lte_band || "-")],
			["5G Cell Lock", ext.cell_lock_5g || "-"],
			["Temperatures (C)", "CPU: " + (temps["cpuss-0-usr"] || "-") + "C | Modem: " + (temps["mdmss-0-usr"] || "-") + "C | PA: " + (temps["modem-lte-sub6-pa2"] || "-") + "C | Ambient: " + (temps["modem-ambient-usr"] || "-") + "C"],
			["GPS / GNSS", ext.gps_enabled ? ("ON (" + (ext.gps_loc || "Searching...") + ")") : "OFF"]
		]));
		root.appendChild(this.renderSmsTable(smsc, smsi));
		root.appendChild(this.renderTable(_("System, Ethernet & LAN Mode"), [
			["CPU / RAM Used / Uptime", (u.cpu_current_usage != null ? u.cpu_current_usage + "%" : "-") + " / " + (u.memory_current_usage != null ? u.memory_current_usage + " MB" : "-") + " / " + up],
			["Ethernet Link", (e.linkStatus || "-") + " (" + (e.speed || "-") + " " + (e.duplex || "-") + ")"],
			["LAN Mode / MTU / MAC", (l.operation_mode || "-") + " / " + (l.mtu || "-") + " / " + (l.mac_address || "-")],
			["Bluetooth", bt.enabled ? "Enabled" : "Disabled"]
		]));
		root.appendChild(this.renderTable(_("Hidden Features: Firewall, VPN & Diagnostics"), [
			["Firewall / DMZ", (fw.firewall_enable ? "Enabled" : "Disabled") + " / DMZ: " + (fw.dmz_enable ? (fw.dmz_ip || "ON") : "OFF")],
			["ALG Passthrough", algOn],
			["OpenVPN / IPsec", (ovpn.status ? "ON" : "OFF") + " / " + (ipsec.status ? "ON" : "OFF")],
			["EoGRE Tunnel (Stock)", (eogreRule.tunnel_name || "-") + " -> " + (eogreRule.remote_endpoint_ip || "-") + " (VLAN " + (eogreRule.vlan || "-") + ")"],
			["IPv6 RADVD", (radvd.enabled ? "Enabled" : "Disabled") + " (Pref: " + (radvd.router_preference || "-") + ", Lifetime: " + (radvd.router_lifetime || "-") + "s)"],
			["Health Monitor / Tcpdump", (hlth.health_monitor_status || "-") + " / Tcpdump: " + (tcpd.status ? "Running" : "Stopped") + " (" + (tcpd.interface || "-") + ", " + (tcpd.size || "-") + "MB)"]
		]));
		root.appendChild(this.renderTable(_("APN & Cellular Scan Config"), [
			["Default APN", (apn.apn_name || "-") + " (" + (apn.apn_connection_type || "-") + ")"],
			["Scan Mode / Bands / Type", (cfg.scan_mode || "-") + " / " + (cfg.scan_bands || "-") + " / " + (cfg.scan_operating_mode || "-")]
		]));
		root.appendChild(this.renderTable(_("WAN Connection"), [
			["Status / Duration", (n.internetConnectionStatus || "-") + " / " + (n.connectionDuration || "-")],
			["IPv4 Address", wan.ipv4Address || "-"],
			["IPv6 Address", wan.ipv6Address || "-"],
			["Gateway / DNS", (wan.gateway || "-") + " / " + (wan.primaryDNS || "-")]
		]));
		root.appendChild(this.renderTable(_("Device & SIM"), [
			["Model / HW", (d.model || "-") + " (" + (d.hardware_version || "-") + ")"],
			["Firmware", d.firmware_version || "-"],
			["IMEI / MSISDN", (d.imei || "-") + " / " + (d.msisdn || "-")],
			["IMSI / ICCID", (d.imsi || "-") + " / " + (d.iccid || "-")]
		]));

		var actions = E("div", { "class": "cbi-page-actions" }, [
			E("button", {
				"class": "cbi-button cbi-button-apply",
				"click": function() { window.location.reload(); }
			}, _("Refresh")),
			" ",
			E("button", {
				"class": "cbi-button cbi-button-action",
				"click": function() {
					var num = prompt(_("Enter recipient phone number (e.g. +919876543210):"));
					if (!num) return;
					var msg = prompt(_("Enter SMS message:"));
					if (!msg) return;
					fs.exec("/usr/bin/odu_json", ["sendsms", num, msg]).then(function(r) {
						ui.addNotification(null, E("p", _("SMS sent: ") + (r.stdout || "OK")));
					});
				}
			}, _("Send SMS")),
			" ",
			E("button", {
				"class": "cbi-button cbi-button-action",
				"click": function() {
					if (confirm(_("Unlock ALL 5G & 4G LTE bands and set mode to AUTO?"))) {
						fs.exec("/usr/bin/odu_json", ["radio", "{\"mode_pref\":\"AUTO\",\"nr5g_band\":\"1:3:5:8:28:40:41:77:78\",\"lte_band\":\"1:3:5:8:40:41\"}"]).then(function() {
							ui.addNotification(null, E("p", _("All 4G/5G bands unlocked (AUTO mode).")));
							window.location.reload();
						});
					}
				}
			}, _("Unlock All Bands")),
			" ",
			E("button", {
				"class": "cbi-button cbi-button-action",
				"click": function() {
					var val = prompt(_("Enter 5G Cell Lock: pci,arfcn,scs,band (e.g. 408,634080,30,78) or \"unlock\":"), "unlock");
					if (val) {
						fs.exec("/usr/bin/odu_json", ["radio", JSON.stringify({ cell_lock_5g: val })]).then(function() {
							ui.addNotification(null, E("p", _("5G Cell Lock updated: ") + val));
							window.location.reload();
						});
					}
				}
			}, _("5G Cell Lock")),
			" ",
			E("button", {
				"class": "cbi-button cbi-button-action",
				"click": function() {
					var next = !ext.gps_enabled;
					fs.exec("/usr/bin/odu_json", ["radio", JSON.stringify({ gps: next })]).then(function() {
						ui.addNotification(null, E("p", _("GPS ") + (next ? "Enabled" : "Disabled")));
						window.location.reload();
					});
				}
			}, ext.gps_enabled ? _("Disable GPS") : _("Enable GPS")),
			" ",
			E("button", {
				"class": "cbi-button cbi-button-action",
				"click": function() {
					var newApn = prompt(_("Enter Default APN name (e.g. jionet or jioairfibermu):"), apn.apn_name || "jionet");
					if (newApn) {
						fs.exec("/usr/bin/odu_json", ["setapn", newApn]).then(function() {
							ui.addNotification(null, E("p", _("APN updated to: ") + newApn));
							window.location.reload();
						});
					}
				}
			}, _("Change APN")),
			" ",
			E("button", {
				"class": "cbi-button cbi-button-action",
				"click": function() {
					var ip = prompt(_("Enter DMZ IPv4 (e.g. 192.168.225.50 for IDU WAN, or \"off\" to disable):"), fw.dmz_ip || "192.168.225.50");
					if (ip) {
						fs.exec("/usr/bin/odu_json", ["setdmz", ip]).then(function() {
							ui.addNotification(null, E("p", _("DMZ updated: ") + ip));
							window.location.reload();
						});
					}
				}
			}, _("Set DMZ")),
			" ",
			E("button", {
				"class": "cbi-button cbi-button-reset",
				"click": function() {
					if (confirm(_("Reboot the 5G ODU (192.168.225.1)?"))) {
						fs.exec("/usr/bin/odu_json", ["reboot"]).then(function() {
							ui.addNotification(null, E("p", _("ODU reboot command sent.")));
						});
					}
				}
			}, _("Reboot ODU"))
		]);
		root.appendChild(actions);
		return root;
	},
	handleSaveApply: null,
	handleSave: null,
	handleReset: null
});
