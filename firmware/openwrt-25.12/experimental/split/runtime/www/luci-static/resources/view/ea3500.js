'use strict';
'require view';
'require fs';

return view.extend({
    load: function() {
        return fs.exec('/usr/sbin/ea3500-diagnostics', []);
    },
    render: function(result) {
        if (result.code !== 0)
            return E('p', {}, '诊断未完成，请在串口运行 ea3500-diagnostics。');

        var summary = [], ports = [], details = [], radios = [], stats = {}, links = {};
        result.stdout.split('\n').forEach(function(line) {
            var port = line.match(/^(eth[01]|ethernet[1-4]|internet) ([01]|NA) (\d+) (\d+) (\d+) (\d+) (\d+)$/);
            var field = line.match(/^(GITHUB_RUN_ID|GITHUB_RUN_ATTEMPT|GITHUB_SHA|OPENWRT_REF|Kernel|UBI0|Timezone|Auto timezone|MemAvailable|SwapFree|SUnreclaim): (.+)$/);
            var link = line.match(/^(eth[01]|ethernet[1-4]|internet) iflink speed duplex phy: \S+ (\d+) (full|half) /);
            var radio = line.match(/^Radio (phy[01]-ap0) (\d+|-) (\d+|-) ([\d.]+)$/);
            var stat = line.match(/^WifiStat (phy[01]-ap0) (ampdu|ok|fail|count) (\d+)$/);
            var counter = line.match(/^(nf_conntrack_count|nf_conntrack_max|bad_peb_count|max_ec|reserved_for_bad|Slab|Shmem|SwapCached): (.+)$/);
            if (link) {
                links[link[1]] = link[2] + (link[3] === 'full' ? ' 全双工' : ' 半双工');
                details.push(line);
            } else if (counter) {
                summary.push([counter[1], counter[2]]);
            } else if (radio) {
                radios.push(radio.slice(1));
            } else if (stat) {
                stats[stat[1] + stat[2]] = stat[3];
            } else if (port) {
                ports.push([port[1], port[2] === '1' ? '已连接' : port[2] === '0' ? '无载波' : '未知'].concat(port.slice(3)));
            } else if (field) {
                summary.push([field[1], field[2]]);
            } else if (line) {
                details.push(line);
            }
        });
        ports.forEach(function(row) {
            row.splice(2, 0, row[1] === '已连接' && links[row[0]] || '—');
        });
        radios.forEach(function(row) {
            ['ampdu','ok','fail','count'].forEach(function(k) { row.push(stats[row[0]+k] || '—'); });
        });
        function table(rows) {
            return E('table', { 'class': 'table' }, rows.map(function(row, i) {
                return E('tr', { 'class': 'tr' }, row.map(function(value) {
                    return E(i ? 'td' : 'th', { 'class': i ? 'td' : 'th', style: 'overflow-wrap:anywhere' },
                        [document.createTextNode(value)]);
                }));
            }));
        }
        return E('div', {}, [
            E('h2', {}, 'EA3500 · 设备诊断'),
            E('p', {}, '单次只读快照。eth0 / eth1 为交换机内部上联，不代表外部网线状态。'),
            table([['接口', '载波', 'Mbps / 双工', '掉链', 'RX 错误', 'TX 错误', 'RX 丢弃', 'TX 丢弃']].concat(ports)),
            table([['版本与系统', '当前值（内存单位 KiB）']].concat(summary)),
            E('h3', {}, '无线与聚合'),
            radios.length ? table([['接口','信道','带宽 MHz','功率 dBm','聚合队列','TX BA 成功','TX BA 失败','异常 RX']].concat(radios)) : E('p', {}, '未取得 AP 快照'),
            E('p', {}, '队列与计数取自最近可见的驱动日志，— 表示无记录。BA 建立成功不代表实际聚合吞吐。'),
            E('details', {}, [
                E('summary', {}, '队列、卸载、内存与外设原始计数'),
                E('pre', { style: 'white-space:pre-wrap;overflow-wrap:anywhere' }, [document.createTextNode(details.join('\n'))])
            ])
        ]);
    },
    handleSaveApply: null,
    handleSave: null,
    handleReset: null
});
