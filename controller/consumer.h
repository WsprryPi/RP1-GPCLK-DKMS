/* SPDX-License-Identifier: GPL-2.0-only OR MIT */
#ifndef RP1_ROUTE_CONSUMER_H
#define RP1_ROUTE_CONSUMER_H
#include "pair.h"

static int pair_get(char *buf, const struct kernel_param *kp)
{
	return sysfs_emit(buf, "%s\n", RP1_PAIR);
}
static const struct kernel_param_ops pair_ops = { .get = pair_get };
module_param_cb(pair_id, &pair_ops, NULL, 0444);

struct rp1_route_ops {
	struct module *owner;
	int (*start)(void);
	int (*stop)(void);
};
int rp1_route_register(const struct rp1_route_ops *ops, const char *pair);
void rp1_route_unregister(void);
bool rp1_route_open(void);
void rp1_route_close(void);
#endif
